import pytest
import os
import yaml
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent.parent.parent


# =============================================================================
# Dockerfile Tests
# =============================================================================
class TestDockerfile:
    """Validates Dockerfile structure and best practices."""

    def test_dockerfile_exists(self):
        assert (ROOT_DIR / "Dockerfile").exists()

    def test_has_multi_stage_build(self):
        content = (ROOT_DIR / "Dockerfile").read_text()
        assert "FROM python:3.12-slim AS builder" in content
        assert "FROM python:3.12-slim AS production" in content

    def test_non_root_user(self):
        content = (ROOT_DIR / "Dockerfile").read_text()
        assert "useradd" in content or "adduser" in content
        assert "USER nyra" in content

    def test_healthcheck_defined(self):
        content = (ROOT_DIR / "Dockerfile").read_text()
        assert "HEALTHCHECK" in content

    def test_no_secrets_in_image(self):
        content = (ROOT_DIR / "Dockerfile").read_text()
        lower = content.lower()
        assert "password=" not in lower
        assert "secret_key=" not in lower
        assert "api_key=" not in lower

    def test_pip_no_cache(self):
        content = (ROOT_DIR / "Dockerfile").read_text()
        assert "--no-cache-dir" in content

    def test_python_unbuffered(self):
        content = (ROOT_DIR / "Dockerfile").read_text()
        assert "PYTHONUNBUFFERED=1" in content

    def test_production_cmd_uses_uvicorn(self):
        content = (ROOT_DIR / "Dockerfile").read_text()
        assert "uvicorn" in content

    def test_exposes_port(self):
        content = (ROOT_DIR / "Dockerfile").read_text()
        assert "EXPOSE 8000" in content


# =============================================================================
# Docker Compose Tests
# =============================================================================
class TestDockerCompose:
    """Validates docker-compose configuration."""

    def test_prod_compose_exists(self):
        assert (ROOT_DIR / "docker-compose.prod.yml").exists()

    def test_dev_compose_exists(self):
        assert (ROOT_DIR / "docker-compose.yml").exists()

    def test_prod_compose_valid_yaml(self):
        content = (ROOT_DIR / "docker-compose.prod.yml").read_text()
        config = yaml.safe_load(content)
        assert "services" in config

    def test_has_postgres_service(self):
        content = (ROOT_DIR / "docker-compose.prod.yml").read_text()
        config = yaml.safe_load(content)
        assert "postgres" in config["services"]

    def test_has_redis_service(self):
        content = (ROOT_DIR / "docker-compose.prod.yml").read_text()
        config = yaml.safe_load(content)
        assert "redis" in config["services"]

    def test_has_nginx_service(self):
        content = (ROOT_DIR / "docker-compose.prod.yml").read_text()
        config = yaml.safe_load(content)
        assert "nginx" in config["services"]

    def test_has_volumes(self):
        content = (ROOT_DIR / "docker-compose.prod.yml").read_text()
        config = yaml.safe_load(content)
        assert "volumes" in config
        assert "postgres_data" in config["volumes"]
        assert "redis_data" in config["volumes"]

    def test_has_networks(self):
        content = (ROOT_DIR / "docker-compose.prod.yml").read_text()
        config = yaml.safe_load(content)
        assert "networks" in config

    def test_depends_on_postgres(self):
        content = (ROOT_DIR / "docker-compose.prod.yml").read_text()
        config = yaml.safe_load(content)
        nyra_svc = config["services"]["nyra"]
        dep_names = [d if isinstance(d, str) else list(d.keys())[0] for d in nyra_svc.get("depends_on", [])]
        assert "postgres" in dep_names

    def test_depends_on_redis(self):
        content = (ROOT_DIR / "docker-compose.prod.yml").read_text()
        config = yaml.safe_load(content)
        nyra_svc = config["services"]["nyra"]
        dep_names = [d if isinstance(d, str) else list(d.keys())[0] for d in nyra_svc.get("depends_on", [])]
        assert "redis" in dep_names

    def test_has_healthcheck(self):
        content = (ROOT_DIR / "docker-compose.prod.yml").read_text()
        config = yaml.safe_load(content)
        nyra_svc = config["services"]["nyra"]
        assert "healthcheck" in nyra_svc

    def test_resource_limits(self):
        content = (ROOT_DIR / "docker-compose.prod.yml").read_text()
        config = yaml.safe_load(content)
        nyra_svc = config["services"]["nyra"]
        assert "deploy" in nyra_svc
        assert "resources" in nyra_svc["deploy"]
        assert "limits" in nyra_svc["deploy"]["resources"]

    def test_monitoring_profiles(self):
        content = (ROOT_DIR / "docker-compose.prod.yml").read_text()
        config = yaml.safe_load(content)
        prom = config["services"]["prometheus"]
        assert "profiles" in prom
        assert "monitoring" in prom["profiles"]


# =============================================================================
# .dockerignore Tests
# =============================================================================
class TestDockerignore:
    """Validates .dockerignore excludes sensitive files."""

    def test_dockerignore_exists(self):
        assert (ROOT_DIR / ".dockerignore").exists()

    def test_excludes_env_files(self):
        content = (ROOT_DIR / ".dockerignore").read_text()
        assert ".env" in content

    def test_excludes_git(self):
        content = (ROOT_DIR / ".dockerignore").read_text()
        assert ".git" in content

    def test_excludes_venv(self):
        content = (ROOT_DIR / ".dockerignore").read_text()
        assert ".venv" in content

    def test_excludes_tests(self):
        content = (ROOT_DIR / ".dockerignore").read_text()
        assert "pytest_cache" in content or ".pytest_cache" in content

    def test_excludes_docs(self):
        content = (ROOT_DIR / ".dockerignore").read_text()
        assert "docs/" in content

    def test_excludes_docker_compose(self):
        content = (ROOT_DIR / ".dockerignore").read_text()
        assert "docker-compose" in content

    def test_excludes_k8s_helm_terraform(self):
        content = (ROOT_DIR / ".dockerignore").read_text()
        assert "k8s/" in content
        assert "helm/" in content
        assert "terraform/" in content


# =============================================================================
# GitHub Actions Tests
# =============================================================================
class TestGitHubActions:
    """Validates CI/CD workflow files."""

    def test_ci_workflow_exists(self):
        assert (ROOT_DIR / ".github" / "workflows" / "ci.yml").exists()

    def test_cd_workflow_exists(self):
        assert (ROOT_DIR / ".github" / "workflows" / "cd.yml").exists()

    def test_db_migrate_workflow_exists(self):
        assert (ROOT_DIR / ".github" / "workflows" / "db-migrate.yml").exists()

    def test_ci_has_lint_job(self):
        content = (ROOT_DIR / ".github" / "workflows" / "ci.yml").read_text()
        assert "lint" in content

    def test_ci_has_test_job(self):
        content = (ROOT_DIR / ".github" / "workflows" / "ci.yml").read_text()
        assert "test" in content

    def test_ci_has_security_scan(self):
        content = (ROOT_DIR / ".github" / "workflows" / "ci.yml").read_text()
        assert "security" in content

    def test_ci_has_docker_build(self):
        content = (ROOT_DIR / ".github" / "workflows" / "ci.yml").read_text()
        assert "docker" in content.lower()

    def test_cd_has_build_job(self):
        content = (ROOT_DIR / ".github" / "workflows" / "cd.yml").read_text()
        assert "build" in content

    def test_cd_has_deploy_staging(self):
        content = (ROOT_DIR / ".github" / "workflows" / "cd.yml").read_text()
        assert "staging" in content

    def test_cd_has_deploy_production(self):
        content = (ROOT_DIR / ".github" / "workflows" / "cd.yml").read_text()
        assert "production" in content

    def test_cd_has_rollback(self):
        content = (ROOT_DIR / ".github" / "workflows" / "cd.yml").read_text()
        assert "rollback" in content.lower()

    def test_db_migrate_has_rollback(self):
        content = (ROOT_DIR / ".github" / "workflows" / "db-migrate.yml").read_text()
        assert "rollback" in content.lower()


# =============================================================================
# Kubernetes Manifests Tests
# =============================================================================
class TestKubernetes:
    """Validates Kubernetes manifests."""

    def _load_yaml(self, filename):
        return yaml.safe_load((ROOT_DIR / "k8s" / filename).read_text())

    def _load_all_yaml(self, filename):
        return list(yaml.safe_load_all((ROOT_DIR / "k8s" / filename).read_text()))

    def _find_kind(self, filename, kind):
        docs = self._load_all_yaml(filename)
        return next((d for d in docs if d and d.get("kind") == kind), None)

    def test_namespace_exists(self):
        assert (ROOT_DIR / "k8s" / "namespace.yaml").exists()

    def test_namespace_valid(self):
        ns = self._load_yaml("namespace.yaml")
        assert ns["kind"] == "Namespace"
        assert ns["metadata"]["name"] == "nyra-production"

    def test_configmap_exists(self):
        assert (ROOT_DIR / "k8s" / "configmap.yaml").exists()

    def test_configmap_valid(self):
        cm = self._load_yaml("configmap.yaml")
        assert cm["kind"] == "ConfigMap"
        assert "ENVIRONMENT" in cm["data"]

    def test_secret_exists(self):
        assert (ROOT_DIR / "k8s" / "secret.yaml").exists()

    def test_secret_has_database_url(self):
        secret = self._load_yaml("secret.yaml")
        assert "DATABASE_URL" in secret["stringData"]

    def test_deployment_exists(self):
        assert (ROOT_DIR / "k8s" / "deployment.yaml").exists()

    def test_deployment_has_replicas(self):
        dep = self._find_kind("deployment.yaml", "Deployment")
        assert dep is not None, "Deployment not found"
        assert dep["spec"]["replicas"] >= 2

    def test_deployment_has_readiness_probe(self):
        dep = self._find_kind("deployment.yaml", "Deployment")
        assert dep is not None
        containers = dep["spec"]["template"]["spec"]["containers"]
        assert any("readinessProbe" in c for c in containers)

    def test_deployment_has_liveness_probe(self):
        dep = self._find_kind("deployment.yaml", "Deployment")
        assert dep is not None
        containers = dep["spec"]["template"]["spec"]["containers"]
        assert any("livenessProbe" in c for c in containers)

    def test_deployment_has_resource_limits(self):
        dep = self._find_kind("deployment.yaml", "Deployment")
        assert dep is not None
        containers = dep["spec"]["template"]["spec"]["containers"]
        assert any("resources" in c and "limits" in c.get("resources", {}) for c in containers)

    def test_deployment_has_security_context(self):
        dep = self._find_kind("deployment.yaml", "Deployment")
        assert dep is not None
        assert "securityContext" in dep["spec"]["template"]["spec"]

    def test_deployment_non_root(self):
        dep = self._find_kind("deployment.yaml", "Deployment")
        assert dep is not None
        sc = dep["spec"]["template"]["spec"]["securityContext"]
        assert sc.get("runAsNonRoot") is True

    def test_deployment_has_pvc(self):
        pvc = self._find_kind("deployment.yaml", "PersistentVolumeClaim")
        assert pvc is not None, "PVC not found in deployment.yaml"

    def test_service_exists(self):
        assert (ROOT_DIR / "k8s" / "service.yaml").exists()

    def test_service_has_cluster_ip(self):
        svc = self._find_kind("service.yaml", "Service")
        assert svc is not None
        assert svc["spec"]["type"] == "ClusterIP"

    def test_ingress_exists(self):
        assert (ROOT_DIR / "k8s" / "ingress.yaml").exists()

    def test_ingress_has_tls(self):
        ing = self._load_yaml("ingress.yaml")
        assert "tls" in ing["spec"]

    def test_ingress_has_ssl_redirect(self):
        ing = self._load_yaml("ingress.yaml")
        assert ing["metadata"]["annotations"].get("nginx.ingress.kubernetes.io/ssl-redirect") == "true"

    def test_hpa_exists(self):
        assert (ROOT_DIR / "k8s" / "hpa.yaml").exists()

    def test_hpa_has_scaling_bounds(self):
        hpa = self._find_kind("hpa.yaml", "HorizontalPodAutoscaler")
        assert hpa is not None
        assert hpa["spec"]["minReplicas"] >= 2
        assert hpa["spec"]["maxReplicas"] >= 5

    def test_hpa_has_cpu_metric(self):
        hpa = self._find_kind("hpa.yaml", "HorizontalPodAutoscaler")
        assert hpa is not None
        metrics = hpa["spec"]["metrics"]
        assert any(m["type"] == "Resource" and m["resource"]["name"] == "cpu" for m in metrics)

    def test_pdb_exists(self):
        pdb = self._find_kind("hpa.yaml", "PodDisruptionBudget")
        assert pdb is not None

    def test_pdb_has_min_available(self):
        pdb = self._find_kind("hpa.yaml", "PodDisruptionBudget")
        assert pdb is not None
        assert pdb["spec"].get("minAvailable", 0) >= 1


# =============================================================================
# Helm Chart Tests
# =============================================================================
class TestHelmChart:
    """Validates Helm chart structure."""

    def test_chart_yaml_exists(self):
        assert (ROOT_DIR / "helm" / "nyra" / "Chart.yaml").exists()

    def test_chart_yaml_valid(self):
        content = (ROOT_DIR / "helm" / "nyra" / "Chart.yaml").read_text()
        chart = yaml.safe_load(content)
        assert chart["name"] == "nyra"
        assert "version" in chart
        assert "appVersion" in chart

    def test_values_yaml_exists(self):
        assert (ROOT_DIR / "helm" / "nyra" / "values.yaml").exists()

    def test_values_has_replicas(self):
        content = (ROOT_DIR / "helm" / "nyra" / "values.yaml").read_text()
        values = yaml.safe_load(content)
        assert "replicaCount" in values

    def test_values_has_image(self):
        content = (ROOT_DIR / "helm" / "nyra" / "values.yaml").read_text()
        values = yaml.safe_load(content)
        assert "image" in values
        assert "repository" in values["image"]

    def test_values_has_resources(self):
        content = (ROOT_DIR / "helm" / "nyra" / "values.yaml").read_text()
        values = yaml.safe_load(content)
        assert "resources" in values

    def test_values_has_autoscaling(self):
        content = (ROOT_DIR / "helm" / "nyra" / "values.yaml").read_text()
        values = yaml.safe_load(content)
        assert "autoscaling" in values

    def test_values_has_ingress(self):
        content = (ROOT_DIR / "helm" / "nyra" / "values.yaml").read_text()
        values = yaml.safe_load(content)
        assert "ingress" in values

    def test_values_has_postgresql(self):
        content = (ROOT_DIR / "helm" / "nyra" / "values.yaml").read_text()
        values = yaml.safe_load(content)
        assert "postgresql" in values

    def test_values_has_redis(self):
        content = (ROOT_DIR / "helm" / "nyra" / "values.yaml").read_text()
        values = yaml.safe_load(content)
        assert "redis" in values

    def test_values_has_monitoring(self):
        content = (ROOT_DIR / "helm" / "nyra" / "values.yaml").read_text()
        values = yaml.safe_load(content)
        assert "monitoring" in values

    def test_templates_directory_exists(self):
        assert (ROOT_DIR / "helm" / "nyra" / "templates").is_dir()

    def test_has_helpers_template(self):
        assert (ROOT_DIR / "helm" / "nyra" / "templates" / "_helpers.tpl").exists()

    def test_has_deployment_template(self):
        assert (ROOT_DIR / "helm" / "nyra" / "templates" / "deployment.yaml").exists()

    def test_has_service_template(self):
        assert (ROOT_DIR / "helm" / "nyra" / "templates" / "service.yaml").exists()

    def test_has_ingress_template(self):
        assert (ROOT_DIR / "helm" / "nyra" / "templates" / "ingress.yaml").exists()

    def test_has_configmap_template(self):
        assert (ROOT_DIR / "helm" / "nyra" / "templates" / "configmap.yaml").exists()

    def test_has_secret_template(self):
        assert (ROOT_DIR / "helm" / "nyra" / "templates" / "secret.yaml").exists()

    def test_has_hpa_template(self):
        assert (ROOT_DIR / "helm" / "nyra" / "templates" / "hpa.yaml").exists()

    def test_has_pvc_template(self):
        assert (ROOT_DIR / "helm" / "nyra" / "templates" / "pvc.yaml").exists()

    def test_has_serviceaccount_template(self):
        assert (ROOT_DIR / "helm" / "nyra" / "templates" / "serviceaccount.yaml").exists()

    def test_deployment_template_has_readiness(self):
        content = (ROOT_DIR / "helm" / "nyra" / "templates" / "deployment.yaml").read_text()
        assert "readinessProbe" in content

    def test_deployment_template_has_liveness(self):
        content = (ROOT_DIR / "helm" / "nyra" / "templates" / "deployment.yaml").read_text()
        assert "livenessProbe" in content


# =============================================================================
# Terraform Tests
# =============================================================================
class TestTerraform:
    """Validates Terraform configuration."""

    def test_main_tf_exists(self):
        assert (ROOT_DIR / "terraform" / "modules" / "nyra" / "main.tf").exists()

    def test_variables_tf_exists(self):
        assert (ROOT_DIR / "terraform" / "modules" / "nyra" / "variables.tf").exists()

    def test_outputs_tf_exists(self):
        assert (ROOT_DIR / "terraform" / "modules" / "nyra" / "outputs.tf").exists()

    def test_production_env_exists(self):
        assert (ROOT_DIR / "terraform" / "environments" / "production" / "main.tf").exists()

    def test_main_tf_has_vpc(self):
        content = (ROOT_DIR / "terraform" / "modules" / "nyra" / "main.tf").read_text()
        assert "module \"vpc\"" in content

    def test_main_tf_has_eks(self):
        content = (ROOT_DIR / "terraform" / "modules" / "nyra" / "main.tf").read_text()
        assert "module \"eks\"" in content

    def test_main_tf_has_rds(self):
        content = (ROOT_DIR / "terraform" / "modules" / "nyra" / "main.tf").read_text()
        assert "aws_rds_cluster" in content

    def test_main_tf_has_redis(self):
        content = (ROOT_DIR / "terraform" / "modules" / "nyra" / "main.tf").read_text()
        assert "aws_elasticache_replication_group" in content

    def test_main_tf_has_s3(self):
        content = (ROOT_DIR / "terraform" / "modules" / "nyra" / "main.tf").read_text()
        assert "aws_s3_bucket" in content

    def test_main_tf_has_encryption(self):
        content = (ROOT_DIR / "terraform" / "modules" / "nyra" / "main.tf").read_text()
        assert "storage_encrypted = true" in content

    def test_main_tf_has_outputs(self):
        content = (ROOT_DIR / "terraform" / "modules" / "nyra" / "outputs.tf").read_text()
        assert "vpc_id" in content
        assert "eks_cluster_endpoint" in content
        assert "rds_endpoint" in content
        assert "redis_endpoint" in content
        assert "s3_bucket" in content

    def test_production_uses_s3_backend(self):
        content = (ROOT_DIR / "terraform" / "environments" / "production" / "main.tf").read_text()
        assert "backend \"s3\"" in content

    def test_production_has_sensitive_vars(self):
        content = (ROOT_DIR / "terraform" / "environments" / "production" / "main.tf").read_text()
        assert "sensitive = true" in content

    def test_variables_are_sensitive(self):
        content = (ROOT_DIR / "terraform" / "modules" / "nyra" / "variables.tf").read_text()
        assert "sensitive = true" in content


# =============================================================================
# Scripts Tests
# =============================================================================
class TestScripts:
    """Validates deployment scripts."""

    def test_deploy_script_exists(self):
        assert (ROOT_DIR / "scripts" / "deploy.sh").exists()

    def test_rollback_script_exists(self):
        assert (ROOT_DIR / "scripts" / "rollback.sh").exists()

    def test_migrate_script_exists(self):
        assert (ROOT_DIR / "scripts" / "migrate.sh").exists()

    def test_backup_script_exists(self):
        assert (ROOT_DIR / "scripts" / "backup.sh").exists()

    def test_quick_deploy_exists(self):
        assert (ROOT_DIR / "scripts" / "quick-deploy.sh").exists()

    def test_init_db_sql_exists(self):
        assert (ROOT_DIR / "scripts" / "init-db.sql").exists()

    def test_deploy_has_blue_green(self):
        content = (ROOT_DIR / "scripts" / "deploy.sh").read_text()
        assert "blue_green" in content

    def test_deploy_has_canary(self):
        content = (ROOT_DIR / "scripts" / "deploy.sh").read_text()
        assert "canary" in content

    def test_deploy_has_rolling(self):
        content = (ROOT_DIR / "scripts" / "deploy.sh").read_text()
        assert "rolling" in content

    def test_deploy_has_health_check(self):
        content = (ROOT_DIR / "scripts" / "deploy.sh").read_text()
        assert "health_check" in content

    def test_deploy_has_preflight(self):
        content = (ROOT_DIR / "scripts" / "deploy.sh").read_text()
        assert "preflight" in content

    def test_rollback_supports_revision(self):
        content = (ROOT_DIR / "scripts" / "rollback.sh").read_text()
        assert "revision" in content.lower()

    def test_migrate_supports_upgrade_downgrade(self):
        content = (ROOT_DIR / "scripts" / "migrate.sh").read_text()
        assert "upgrade" in content
        assert "downgrade" in content

    def test_backup_has_s3_upload(self):
        content = (ROOT_DIR / "scripts" / "backup.sh").read_text()
        assert "aws s3" in content

    def test_backup_has_retention(self):
        content = (ROOT_DIR / "scripts" / "backup.sh").read_text()
        assert "retention" in content.lower() or "RETENTION" in content

    def test_scripts_are_bash(self):
        for name in ["deploy.sh", "rollback.sh", "migrate.sh", "backup.sh", "quick-deploy.sh"]:
            content = (ROOT_DIR / "scripts" / name).read_text()
            assert content.startswith("#!/usr/bin/env bash") or content.startswith("#!/bin/bash")

    def test_scripts_use_set_e(self):
        for name in ["deploy.sh", "rollback.sh", "migrate.sh", "backup.sh"]:
            content = (ROOT_DIR / "scripts" / name).read_text()
            assert "set -euo pipefail" in content


# =============================================================================
# Nginx Tests
# =============================================================================
class TestNginx:
    """Validates nginx configuration."""

    def test_nginx_conf_exists(self):
        assert (ROOT_DIR / "nginx" / "nginx.conf").exists()

    def test_has_upstream(self):
        content = (ROOT_DIR / "nginx" / "nginx.conf").read_text()
        assert "upstream nyra_backend" in content

    def test_has_ssl(self):
        content = (ROOT_DIR / "nginx" / "nginx.conf").read_text()
        assert "ssl" in content

    def test_has_rate_limiting(self):
        content = (ROOT_DIR / "nginx" / "nginx.conf").read_text()
        assert "limit_req_zone" in content

    def test_has_security_headers(self):
        content = (ROOT_DIR / "nginx" / "nginx.conf").read_text()
        assert "X-Frame-Options" in content
        assert "X-Content-Type-Options" in content
        assert "Strict-Transport-Security" in content

    def test_has_gzip(self):
        content = (ROOT_DIR / "nginx" / "nginx.conf").read_text()
        assert "gzip on" in content

    def test_has_websocket_support(self):
        content = (ROOT_DIR / "nginx" / "nginx.conf").read_text()
        assert "Upgrade" in content
        assert "websocket" in content.lower() or "upgrade" in content.lower()

    def test_has_health_endpoint(self):
        content = (ROOT_DIR / "nginx" / "nginx.conf").read_text()
        assert "/health" in content

    def test_metrics_restricted(self):
        content = (ROOT_DIR / "nginx" / "nginx.conf").read_text()
        assert "allow 10.0.0.0/8" in content
        assert "deny all" in content

    def test_http_redirects_to_https(self):
        content = (ROOT_DIR / "nginx" / "nginx.conf").read_text()
        assert "return 301 https" in content


# =============================================================================
# Environment Files Tests
# =============================================================================
class TestEnvironmentFiles:
    """Validates environment configuration files."""

    def test_production_env_exists(self):
        assert (ROOT_DIR / "env" / "production.env").exists()

    def test_staging_env_exists(self):
        assert (ROOT_DIR / "env" / "staging.env").exists()

    def test_production_has_required_vars(self):
        content = (ROOT_DIR / "env" / "production.env").read_text()
        assert "ENVIRONMENT=" in content
        assert "SECRET_KEY=" in content
        assert "DATABASE_URL=" in content
        assert "REDIS_URL=" in content
        assert "JWT_SECRET=" in content

    def test_production_debug_false(self):
        content = (ROOT_DIR / "env" / "production.env").read_text()
        for line in content.splitlines():
            if line.startswith("DEBUG="):
                assert line == "DEBUG=false"

    def test_staging_has_debug_true(self):
        content = (ROOT_DIR / "env" / "staging.env").read_text()
        for line in content.splitlines():
            if line.startswith("DEBUG="):
                assert line == "DEBUG=true"

    def test_no_real_secrets_in_env_files(self):
        for name in ["production.env", "staging.env"]:
            content = (ROOT_DIR / "env" / name).read_text()
            for line in content.splitlines():
                if "=" in line and not line.startswith("#"):
                    key, _, value = line.partition("=")
                    if "SECRET" in key or "PASSWORD" in key or "KEY" in key:
                        assert not value.startswith("real-"), f"Real secret in {name}: {key}"


# =============================================================================
# Documentation Tests
# =============================================================================
class TestDocumentation:
    """Validates deployment documentation."""

    def _read(self, *parts):
        return (ROOT_DIR / Path(*parts)).read_text(encoding="utf-8")

    def test_deployment_doc_exists(self):
        assert (ROOT_DIR / "docs" / "DEPLOYMENT.md").exists()

    def test_infrastructure_doc_exists(self):
        assert (ROOT_DIR / "docs" / "INFRASTRUCTURE.md").exists()

    def test_deployment_covers_dev(self):
        content = self._read("docs", "DEPLOYMENT.md")
        assert "Development" in content or "dev" in content.lower()

    def test_deployment_covers_production(self):
        content = self._read("docs", "DEPLOYMENT.md")
        assert "Production" in content or "Kubernetes" in content

    def test_deployment_covers_rollback(self):
        content = self._read("docs", "DEPLOYMENT.md")
        assert "Rollback" in content or "rollback" in content

    def test_deployment_covers_backup(self):
        content = self._read("docs", "DEPLOYMENT.md")
        assert "Backup" in content or "backup" in content

    def test_infrastructure_has_architecture_diagram(self):
        content = self._read("docs", "INFRASTRUCTURE.md")
        has_code_block = "```" in content or "\u2500" in content or "\u2502" in content
        assert has_code_block

    def test_infrastructure_covers_security(self):
        content = self._read("docs", "INFRASTRUCTURE.md")
        assert "security" in content.lower()

    def test_infrastructure_covers_dr(self):
        content = self._read("docs", "INFRASTRUCTURE.md")
        assert "disaster recovery" in content.lower() or "rpo" in content.lower() or "rto" in content.lower()
