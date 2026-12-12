terraform {
  required_version = ">= 1.10.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

variable "aws_region" {
  description = "AWS Academy lab region."
  type        = string
  default     = "us-east-1"
}

variable "api_instance_type" {
  description = "EC2 instance type for the API."
  type        = string
  default     = "t3.micro"
}

variable "frontend_origin" {
  description = "Browser origin allowed to call the API."
  type        = string
  default     = "https://andrepontde.github.io"
}

variable "database_password" {
  description = "Password for the PostgreSQL database."
  type        = string
  sensitive   = true

  validation {
    condition     = can(regex("^[A-Za-z0-9_-]{32,}$", var.database_password))
    error_message = "Use at least 32 characters containing only letters, numbers, underscores, or hyphens."
  }
}

variable "jwt_secret_key" {
  description = "Secret used to sign API authentication tokens."
  type        = string
  sensitive   = true

  validation {
    condition     = can(regex("^[A-Za-z0-9_-]{32,}$", var.jwt_secret_key))
    error_message = "Use at least 32 characters containing only letters, numbers, underscores, or hyphens."
  }
}

data "aws_vpc" "default" {
  default = true
}

data "aws_ip_ranges" "ec2_instance_connect" {
  services = ["EC2_INSTANCE_CONNECT"]
  regions  = [var.aws_region]
}

data "aws_subnets" "default" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }
}

data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"]
  }

  filter {
    name   = "architecture"
    values = ["x86_64"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

resource "aws_security_group" "api" {
  name        = "brave-service-api"
  description = "Public Brave Service API"
  vpc_id      = data.aws_vpc.default.id

  ingress {
    description = "SSH through EC2 Instance Connect; no EC2 key pair required"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = data.aws_ip_ranges.ec2_instance_connect.cidr_blocks
  }

  ingress {
    description = "HTTP API"
    from_port   = 8000
    to_port     = 8000
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "database" {
  name        = "brave-service-rds"
  description = "PostgreSQL access from the API EC2 only"
  vpc_id      = data.aws_vpc.default.id

  ingress {
    description     = "PostgreSQL from the API security group"
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.api.id]
  }
}

resource "aws_db_subnet_group" "database" {
  name       = "brave-service"
  subnet_ids = data.aws_subnets.default.ids

  tags = {
    Name = "brave-service-database"
  }
}

resource "aws_db_instance" "database" {
  identifier                 = "brave-service-db"
  engine                     = "postgres"
  instance_class             = "db.t3.micro"
  allocated_storage          = 20
  storage_type               = "gp3"
  storage_encrypted          = true
  db_name                    = "brave_service"
  username                   = "brave_service"
  password                   = var.database_password
  db_subnet_group_name       = aws_db_subnet_group.database.name
  vpc_security_group_ids     = [aws_security_group.database.id]
  publicly_accessible        = false
  multi_az                   = false
  backup_retention_period    = 0
  deletion_protection        = false
  skip_final_snapshot        = true
  delete_automated_backups   = true
  auto_minor_version_upgrade = true
  apply_immediately          = true

  tags = {
    Name = "brave-service-database"
  }
}

resource "aws_instance" "api" {
  ami                         = data.aws_ami.ubuntu.id
  instance_type               = var.api_instance_type
  subnet_id                   = data.aws_subnets.default.ids[0]
  vpc_security_group_ids      = [aws_security_group.api.id]
  associate_public_ip_address = true

  root_block_device {
    volume_size           = 20
    volume_type           = "gp3"
    encrypted             = true
    delete_on_termination = true
  }

  user_data = <<-SCRIPT
    #!/bin/bash
    set -euxo pipefail
    export DEBIAN_FRONTEND=noninteractive

    apt-get update
    apt-get install -y ca-certificates curl ec2-instance-connect git postgresql-client python3.12-venv
    curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin sh

    git clone --branch main https://github.com/andrepontde/brave-service.git /opt/brave-service
    cd /opt/brave-service
    /usr/local/bin/uv sync --locked --no-dev

    cat > /etc/brave-service.env <<'ENV'
    DATABASE_URL=postgresql+psycopg://brave_service:${var.database_password}@${aws_db_instance.database.address}:5432/brave_service
    JWT_SECRET_KEY=${var.jwt_secret_key}
    CORS_ORIGINS=${var.frontend_origin},http://localhost:5173,http://127.0.0.1:5173
    ENV
    chmod 600 /etc/brave-service.env

    for attempt in $(seq 1 120); do
      if pg_isready -h ${aws_db_instance.database.address} -p 5432; then
        break
      fi
      sleep 5
    done
    pg_isready -h ${aws_db_instance.database.address} -p 5432
    /usr/local/bin/uv run alembic upgrade head
    chown -R ubuntu:ubuntu /opt/brave-service

    cat > /etc/systemd/system/brave-service.service <<'UNIT'
    [Unit]
    Description=Brave Service API
    After=network-online.target
    Wants=network-online.target

    [Service]
    Type=simple
    User=ubuntu
    WorkingDirectory=/opt/brave-service
    EnvironmentFile=/etc/brave-service.env
    ExecStart=/opt/brave-service/.venv/bin/uvicorn brave_service.main:app --host 0.0.0.0 --port 8000
    Restart=always
    RestartSec=5

    [Install]
    WantedBy=multi-user.target
    UNIT
    systemctl daemon-reload
    systemctl enable --now brave-service
  SCRIPT

  depends_on = [aws_db_instance.database]

  tags = {
    Name = "brave-service-api"
  }
}

resource "aws_eip" "api" {
  domain = "vpc"

  tags = {
    Name = "brave-service-api"
  }
}

resource "aws_eip_association" "api" {
  instance_id   = aws_instance.api.id
  allocation_id = aws_eip.api.id
}

output "api_public_ip" {
  description = "Elastic IP for the API; it remains stable until infrastructure is destroyed."
  value       = aws_eip.api.public_ip
}

output "api_url" {
  description = "HTTP API URL. Use /api/v1 for the frontend API base."
  value       = "http://${aws_eip.api.public_ip}:8000"
}

output "database_endpoint" {
  description = "Private RDS endpoint, accessible only from the API EC2."
  value       = aws_db_instance.database.address
}
