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
