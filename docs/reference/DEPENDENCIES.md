# Dependency Version Rationale

This document explains the version constraints chosen for each dependency in the Rhiza project.

## Overview

Rhiza uses carefully selected version constraints to balance stability, features, and future compatibility. This document provides the rationale for each constraint.

## Philosophy

Our dependency management follows these principles:

1. **Stability First**: Use stable versions that have been battle-tested in production
2. **Security**: Stay current enough to receive security updates
3. **Breaking Changes**: Avoid major version bumps that could introduce breaking changes
4. **Ecosystem Compatibility**: Ensure dependencies work well together
5. **Automated Updates**: Rely on Renovate to keep dependencies current within constraints

## Python Version

**Constraint**: `>=3.11`

**Rationale**:
- Python 3.11 introduces significant performance improvements (10-60% faster than 3.10)
- Provides modern syntax features like exception groups and `typing` improvements
- Maintains compatibility with most modern development environments
- Balances adoption (avoiding too new) with capability (avoiding too old)
- All dependencies support Python 3.11+

## Development Dependencies

### pyyaml

**Constraint**: `>=6.0,<7.0`

**Rationale**:
- **Lower Bound (6.0)**: 
  - Stable, mature YAML parser
  - Security fixes for safe loading
  - Python 3.6+ support (well beyond our 3.11 requirement)
- **Upper Bound (<7.0)**: Major version bump may introduce:
  - Breaking changes to parsing behavior
  - Changes to safe loading defaults
  - Updated error handling
- **Use Case**: YAML parsing in validation scripts (`.rhiza/` tooling)
- **Update Strategy**: Auto-merge minor/patch updates within 6.x

## Production Dependencies

**None**: Rhiza is a template system and has zero runtime dependencies. The dependencies above are in the `test` group of `[dependency-groups]` and are only needed for development and testing.

## Notebook Dependencies

Notebooks in `docs/notebooks/` declare their own dependencies in a PEP 723 header and run in an isolated environment built from it. They are not part of `pyproject.toml` or `uv.lock`.

## Dependency Management Process

### Adding New Dependencies

When adding dependencies:

1. **Research**: Check release notes for recent major versions
2. **Constrain**: Use `>=X.Y,<(X+1).0` for major version pinning
3. **Document**: Add inline comment explaining the purpose
4. **Test**: Verify with `make test` and `make deps`
5. **Update This Doc**: Add entry to this file explaining the constraint rationale

### Updating Dependencies

Dependencies are automatically updated by Renovate:

- **Schedule**: Nightly checks for updates
- **Auto-merge**: Minor and patch updates within version constraints
- **Manual Review**: Major version bumps require human approval
- **Testing**: All updates trigger full CI pipeline

### Reviewing Version Constraints

Version constraints should be reviewed:

- **Quarterly**: Check if constraints are still appropriate
- **Before Major Releases**: Ensure dependencies are current
- **When Issues Arise**: If a specific version causes problems
- **On Security Advisories**: Immediately if a vulnerability is discovered

## Security Considerations

### Renovate Integration

- Automated dependency updates run nightly
- Security patches are auto-merged when safe
- Full test suite runs on every update
- Dependency vulnerability scanning via GitHub Security
- A weekly `pip-audit` of the committed `uv.lock` (the `advisories` job in
  `rhiza_weekly.yml`), which also covers GitLab, where there is no Dependabot

### Advisory Monitoring

Dependencies are monitored for:

- CVE (Common Vulnerabilities and Exposures) reports
- Security advisories from package maintainers
- Deprecation notices
- End-of-life announcements

## References

- **uv Documentation**: [https://docs.astral.sh/uv/](https://docs.astral.sh/uv/)
- **Renovate Configuration**: See `renovate.json` in repository root
- **Package Homepages**:
  - pyyaml: [https://pyyaml.org/](https://pyyaml.org/)

## FAQ

**Q: Can I add a new dependency?**  
A: Yes, but ensure it's necessary and follows the principles above. Use `uv add` to add it and document the rationale in this file.

**Q: What if I need a newer version for a specific feature?**  
A: Update the lower bound and document the reason. Run full tests and get PR approval.

**Q: How do I check for outdated dependencies?**  
A: Run `uv lock --upgrade` to see available updates. Renovate also creates PRs automatically.
