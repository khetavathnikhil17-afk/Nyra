"""
Tests for Deployment Infrastructure — Docker, Environment, Health, Validation.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest


# ────────────────────────── Environment Loading ──────────────────────────


class TestEnvironmentProfiles:
    """Tests for environment profile files."""

    def test_env_development_exists(self):
        env_file = Path(__file__).parent.parent / ".env.development"
        assert env_file.exists(), ".env.development not found"

    def test_env_testing_exists(self):
        env_file = Path(__file__).parent.parent / ".env.testing"
        assert env_file.exists(), ".env.testing not found"

    def test_env_staging_exists(self):
        env_file = Path(__file__).parent.parent / ".env.staging"
        assert env_file.exists(), ".env.staging not found"

    def test_env_production_exists(self):
        env_file = Path(__file__).parent.parent / ".env.production"
        assert env_file.exists(), ".env.production not found"

    def test_env_development_has_required_vars(self):
        env_file = Path(__file__).parent.parent / ".env.development"
        content = env_file.read_text()
        required = ["APP_NAME", "SECRET_KEY", "DATABASE_URL", "ENVIRONMENT"]
        for var in required:
            assert var in content, f"{var} missing from .env.development"

    def test_env_testing_has_testing_env(self):
        env_file = Path(__file__).parent.parent / ".env.testing"
        content = env_file.read_text()
        assert "ENVIRONMENT=testing" in content

    def test_env_production_has_production_env(self):
        env_file = Path(__file__).parent.parent / ".env.production"
        content = env_file.read_text()
        assert "ENVIRONMENT=production" in content


# ────────────────────────── Docker Configuration ──────────────────────────


class TestDockerConfiguration:
    """Tests for Docker configuration files."""

    def test_dockerfile_exists(self):
        dockerfile = Path(__file__).parent.parent / "Dockerfile"
        assert dockerfile.exists(), "Dockerfile not found"

    def test_dockerfile_has_multi_stage(self):
        dockerfile = Path(__file__).parent.parent / "Dockerfile"
        content = dockerfile.read_text()
        assert "FROM" in content
        assert "AS frontend-builder" in content
        assert "AS builder" in content
        assert "AS production" in content

    def test_dockerfile_has_healthcheck(self):
        dockerfile = Path(__file__).parent.parent / "Dockerfile"
        content = dockerfile.read_text()
        assert "HEALTHCHECK" in content

    def test_dockerfile_has_non_root_user(self):
        dockerfile = Path(__file__).parent.parent / "Dockerfile"
        content = dockerfile.read_text()
        assert "useradd" in content
        assert "USER nyra" in content

    def test_dockerfile_has_labels(self):
        dockerfile = Path(__file__).parent.parent / "Dockerfile"
        content = dockerfile.read_text()
        assert "org.opencontainers.image" in content

    def test_compose_prod_exists(self):
        compose = Path(__file__).parent.parent / "docker-compose.prod.yml"
        assert compose.exists(), "docker-compose.prod.yml not found"

    def test_compose_prod_has_required_services(self):
        compose = Path(__file__).parent.parent / "docker-compose.prod.yml"
        content = compose.read_text()
        required = ["nyra:", "postgres:", "redis:", "nginx:"]
        for service in required:
            assert service in content, f"Service {service} missing from docker-compose.prod.yml"

    def test_compose_prod_has_healthchecks(self):
        compose = Path(__file__).parent.parent / "docker-compose.prod.yml"
        content = compose.read_text()
        assert "healthcheck:" in content

    def test_compose_prod_has_restart_policy(self):
        compose = Path(__file__).parent.parent / "docker-compose.prod.yml"
        content = compose.read_text()
        assert "restart:" in content

    def test_compose_prod_has_resource_limits(self):
        compose = Path(__file__).parent.parent / "docker-compose.prod.yml"
        content = compose.read_text()
        assert "resources:" in content
        assert "limits:" in content


# ────────────────────────── Kubernetes Manifests ──────────────────────────


class TestKubernetesManifests:
    """Tests for Kubernetes manifest files."""

    def test_k8s_directory_exists(self):
        k8s_dir = Path(__file__).parent.parent / "k8s"
        assert k8s_dir.exists(), "k8s/ directory not found"

    def test_deployment_yaml_exists(self):
        deploy = Path(__file__).parent.parent / "k8s" / "deployment.yaml"
        assert deploy.exists()

    def test_deployment_has_rolling_update(self):
        deploy = Path(__file__).parent.parent / "k8s" / "deployment.yaml"
        content = deploy.read_text()
        assert "RollingUpdate" in content
        assert "maxSurge" in content
        assert "maxUnavailable" in content

    def test_deployment_has_probes(self):
        deploy = Path(__file__).parent.parent / "k8s" / "deployment.yaml"
        content = deploy.read_text()
        assert "livenessProbe" in content
        assert "readinessProbe" in content
        assert "startupProbe" in content

    def test_deployment_has_security_context(self):
        deploy = Path(__file__).parent.parent / "k8s" / "deployment.yaml"
        content = deploy.read_text()
        assert "runAsNonRoot" in content

    def test_networkpolicy_exists(self):
        np = Path(__file__).parent.parent / "k8s" / "networkpolicy.yaml"
        assert np.exists()

    def test_pdb_exists(self):
        pdb = Path(__file__).parent.parent / "k8s" / "pdb.yaml"
        assert pdb.exists()


# ────────────────────────── Helm Chart ──────────────────────────


class TestHelmChart:
    """Tests for Helm chart files."""

    def test_helm_directory_exists(self):
        helm_dir = Path(__file__).parent.parent / "helm" / "nyra"
        assert helm_dir.exists()

    def test_chart_yaml_exists(self):
        chart = Path(__file__).parent.parent / "helm" / "nyra" / "Chart.yaml"
        assert chart.exists()

    def test_values_yaml_exists(self):
        values = Path(__file__).parent.parent / "helm" / "nyra" / "values.yaml"
        assert values.exists()

    def test_templates_exist(self):
        templates_dir = Path(__file__).parent.parent / "helm" / "nyra" / "templates"
        assert templates_dir.exists()
        required = [
            "deployment.yaml",
            "service.yaml",
            "ingress.yaml",
            "configmap.yaml",
            "secret.yaml",
            "hpa.yaml",
            "serviceaccount.yaml",
        ]
        for template in required:
            assert (templates_dir / template).exists(), f"Template {template} not found"

    def test_helpers_exists(self):
        helpers = Path(__file__).parent.parent / "helm" / "nyra" / "templates" / "_helpers.tpl"
        assert helpers.exists()

    def test_test_template_exists(self):
        test = Path(__file__).parent.parent / "helm" / "nyra" / "templates" / "test-connection.yaml"
        assert test.exists()

    def test_values_has_autoscaling(self):
        values = Path(__file__).parent.parent / "helm" / "nyra" / "values.yaml"
        content = values.read_text()
        assert "autoscaling:" in content
        assert "minReplicas" in content
        assert "maxReplicas" in content


# ────────────────────────── GitHub Actions ──────────────────────────


class TestGitHubActions:
    """Tests for GitHub Actions workflow files."""

    def test_github_dir_exists(self):
        gh_dir = Path(__file__).parent.parent / ".github" / "workflows"
        assert gh_dir.exists()

    def test_ci_workflow_exists(self):
        ci = Path(__file__).parent.parent / ".github" / "workflows" / "ci.yml"
        assert ci.exists()

    def test_cd_workflow_exists(self):
        cd = Path(__file__).parent.parent / ".github" / "workflows" / "cd.yml"
        assert cd.exists()

    def test_pr_validation_exists(self):
        pr = Path(__file__).parent.parent / ".github" / "workflows" / "pr-validation.yml"
        assert pr.exists()

    def test_ci_has_lint_job(self):
        ci = Path(__file__).parent.parent / ".github" / "workflows" / "ci.yml"
        content = ci.read_text()
        assert "lint:" in content
        assert "ruff" in content

    def test_ci_has_test_job(self):
        ci = Path(__file__).parent.parent / ".github" / "workflows" / "ci.yml"
        content = ci.read_text()
        assert "test:" in content
        assert "pytest" in content

    def test_ci_has_security_job(self):
        ci = Path(__file__).parent.parent / ".github" / "workflows" / "ci.yml"
        content = ci.read_text()
        assert "security:" in content
        assert "pip-audit" in content


# ────────────────────────── Scripts ──────────────────────────


class TestScripts:
    """Tests for deployment scripts."""

    def test_scripts_directory_exists(self):
        scripts_dir = Path(__file__).parent.parent / "scripts"
        assert scripts_dir.exists()

    def test_backup_script_exists(self):
        script = Path(__file__).parent.parent / "scripts" / "backup.sh"
        assert script.exists()

    def test_rollback_script_exists(self):
        script = Path(__file__).parent.parent / "scripts" / "rollback.sh"
        assert script.exists()

    def test_deploy_script_exists(self):
        script = Path(__file__).parent.parent / "scripts" / "deploy.sh"
        assert script.exists()

    def test_release_script_exists(self):
        script = Path(__file__).parent.parent / "scripts" / "release.sh"
        assert script.exists()

    def test_validate_script_exists(self):
        script = Path(__file__).parent.parent / "scripts" / "validate-deployment.sh"
        assert script.exists()

    def test_restore_script_exists(self):
        script = Path(__file__).parent.parent / "scripts" / "restore.sh"
        assert script.exists()

    def test_init_db_sql_exists(self):
        script = Path(__file__).parent.parent / "scripts" / "init-db.sql"
        assert script.exists()


# ────────────────────────── Documentation ──────────────────────────


class TestDocumentation:
    """Tests for deployment documentation."""

    def test_deployment_doc_exists(self):
        doc = Path(__file__).parent.parent / "DEPLOYMENT.md"
        assert doc.exists()

    def test_operations_doc_exists(self):
        doc = Path(__file__).parent.parent / "OPERATIONS.md"
        assert doc.exists()

    def test_runbook_exists(self):
        doc = Path(__file__).parent.parent / "RUNBOOK.md"
        assert doc.exists()

    def test_backup_doc_exists(self):
        doc = Path(__file__).parent.parent / "BACKUP.md"
        assert doc.exists()

    def test_disaster_recovery_exists(self):
        doc = Path(__file__).parent.parent / "DISASTER_RECOVERY.md"
        assert doc.exists()

    def test_release_process_exists(self):
        doc = Path(__file__).parent.parent / "RELEASE_PROCESS.md"
        assert doc.exists()


# ────────────────────────── Configuration ──────────────────────────


class TestConfiguration:
    """Tests for code quality configuration."""

    def test_pyproject_has_ruff_config(self):
        pyproject = Path(__file__).parent.parent / "pyproject.toml"
        content = pyproject.read_text()
        assert "[tool.ruff]" in content

    def test_pyproject_has_black_config(self):
        pyproject = Path(__file__).parent.parent / "pyproject.toml"
        content = pyproject.read_text()
        assert "[tool.black]" in content

    def test_pyproject_has_isort_config(self):
        pyproject = Path(__file__).parent.parent / "pyproject.toml"
        content = pyproject.read_text()
        assert "[tool.isort]" in content

    def test_pyproject_has_mypy_config(self):
        pyproject = Path(__file__).parent.parent / "pyproject.toml"
        content = pyproject.read_text()
        assert "[tool.mypy]" in content

    def test_pyproject_has_bandit_config(self):
        pyproject = Path(__file__).parent.parent / "pyproject.toml"
        content = pyproject.read_text()
        assert "[tool.bandit]" in content

    def test_pyproject_has_quality_deps(self):
        pyproject = Path(__file__).parent.parent / "pyproject.toml"
        content = pyproject.read_text()
        assert "quality" in content
        assert "ruff" in content
        assert "black" in content
        assert "mypy" in content
        assert "bandit" in content


# ────────────────────────── Monitoring ──────────────────────────


class TestMonitoring:
    """Tests for monitoring configuration."""

    def test_prometheus_config_exists(self):
        config = Path(__file__).parent.parent / "prometheus" / "prometheus.yml"
        assert config.exists()

    def test_alert_rules_exists(self):
        rules = Path(__file__).parent.parent / "prometheus" / "alert_rules.yml"
        assert rules.exists()

    def test_grafana_dashboards_exist(self):
        grafana_dir = Path(__file__).parent.parent / "grafana"
        assert grafana_dir.exists()
        dashboards = list(grafana_dir.glob("*.json"))
        assert len(dashboards) >= 3, f"Expected 3+ dashboards, found {len(dashboards)}"
