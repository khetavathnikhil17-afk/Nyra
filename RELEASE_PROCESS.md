# RELEASE_PROCESS.md — Nyra Release Process

## Versioning

Nyra follows Semantic Versioning (SemVer):

- **MAJOR**: Breaking changes
- **MINOR**: New features (backward compatible)
- **PATCH**: Bug fixes (backward compatible)

## Release Steps

### 1. Prepare Release

```bash
# Bump version (patch/minor/major)
./scripts/release.sh patch
```

This will:
- Update version in pyproject.toml
- Generate changelog entry
- Create git tag

### 2. Review Changes

```bash
# Review what changed
git log --oneline v0.1.0..v0.1.1

# Review changelog
cat CHANGELOG.md
```

### 3. Push Release

```bash
# Push commits and tags
git push origin main --tags
```

### 4. Automated CD Pipeline

The CD pipeline will automatically:
1. Build Docker image
2. Push to GitHub Container Registry
3. Deploy to staging
4. Run smoke tests
5. Deploy to production (if tag)
6. Run validation

### 5. Verify Deployment

```bash
# Run validation
./scripts/validate-deployment.sh https://nyra.ai
```

## Release Checklist

- Version bumped in pyproject.toml
- CHANGELOG.md updated
- All tests passing
- Security scan clean
- Documentation updated
- Staging deployment verified
- Production deployment verified
- Monitoring dashboards reviewed

## Hotfix Process

For critical production issues:

1. Create hotfix branch from main
2. Fix the issue
3. Bump patch version
4. Push and create PR
5. Merge to main
6. Tag and push

```bash
git checkout -b hotfix/critical-fix
# Make changes
./scripts/release.sh patch
git push origin main --tags
```

## Rollback

If a release causes issues:

```bash
# Kubernetes rollback
./scripts/rollback.sh

# Or manual rollback
kubectl rollout undo deployment/nyra -n nyra-production
```

## Release Artifacts

Each release produces:
- Docker image: `ghcr.io/nyra/nyra:v{VERSION}`
- Git tag: `v{VERSION}`
- CHANGELOG entry
- GitHub Release (optional)
