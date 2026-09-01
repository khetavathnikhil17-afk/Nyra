# =============================================================================
# Nyra — Production Environment (Terraform)
# =============================================================================

terraform {
  backend "s3" {
    bucket         = "nyra-terraform-state"
    key            = "production/terraform.tfstate"
    region         = "us-east-1"
    dynamodb_table = "terraform-lock"
    encrypt        = true
  }
}

provider "aws" {
  region = "us-east-1"
}

module "nyra" {
  source = "../../modules/nyra"

  project     = "nyra"
  environment = "production"
  region      = "us-east-1"

  db_password = var.db_password
  secret_key  = var.secret_key
  jwt_secret  = var.jwt_secret

  domain = "nyra.ai"

  eks_cluster_version = "1.29"
  node_instance_types = ["t3.xlarge"]
  node_desired_size   = 3
  node_min_size       = 2
  node_max_size       = 10

  db_instance_class   = "db.r6g.large"
  db_allocated_storage = 100

  redis_node_type = "cache.r6g.large"

  tags = {
    Team = "nyra"
  }
}

variable "db_password" {
  type      = string
  sensitive = true
}

variable "secret_key" {
  type      = string
  sensitive = true
}

variable "jwt_secret" {
  type      = string
  sensitive = true
}

output "vpc_id" {
  value = module.nyra.vpc_id
}

output "eks_cluster_endpoint" {
  value = module.nyra.eks_cluster_endpoint
}

output "rds_endpoint" {
  value = module.nyra.rds_endpoint
}

output "redis_endpoint" {
  value = module.nyra.redis_endpoint
}

output "s3_bucket" {
  value = module.nyra.s3_bucket
}
