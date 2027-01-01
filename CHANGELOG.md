# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com),
and entries are generated from [Conventional Commits](https://www.conventionalcommits.org).

## [1.19.0] - 2027-01-01

### New Features
- *(core)* Catch read_text and write_text without an encoding (#2110)
- *(python-core)* Require text files to name their encoding (#2109)

### Bug Fixes
- Drop four hooks that rhiza-hooks is removing (#2106) (#2107)

### Documentation
- Describe the mapping of secret names in template.yml (#2113)

### Dependencies
- *(deps)* Bump rhiza-hooks from 2.1.0 to 3.0.0 (#2108)

### Maintenance
- Stop importing private names across modules (#2111)
- Bump rhiza-task to 1.22.0 and document the opt-in checks (#2114)

## [1.18.1] - 2026-12-30

### Bug Fixes
- Fail the GitLab notebook job when the folder lookup fails (#1989) (#1993)
- Write the nosec reasons in conda_recipe.py so bandit reads them (#2004) (#2008)
- Read every check run in the fleet report, not only the first 100 (#2005) (#2009)
- Let the GitLab review job fetch its target branch (#2014) (#2021)
- Pin the GitLab uv image by digest (#2017) (#2023)
- Pin the Claude Code install in the GitLab review job (#2015) (#2028)
- Report an out-of-range index in a conda recipe as a recipe error (#2019) (#2025)
- Let the fleet report honour a long wait that fits its budget (#2030) (#2033)
- Stop the GitLab review job trying to comment with the job token (#2031) (#2034)
- Let the GitHub review job post its comment, and nothing else (#2037) (#2041)
- Keep package metadata in the Docker image (#2036) (#2040)
- Move the sync engine to rhiza-claude v1.1.0 and let Renovate update it (#2038) (#2042)
- Pin the tools local.mk and the devcontainer download (#2039) (#2043)
- Write readable GitLab release notes (#2045) (#2050)
- Keep access tokens out of the GitLab Renovate log (#2046) (#2051)
- Publish GitLab releases to PyPI (#2044) (#2049)
- Include only the GitLab pipelines a project has (#2054) (#2055)
- Run each GitLab gate once per push (#2057) (#2065)
- Test each Python version the GitLab matrix names (#2056) (#2066)
- Let the GitLab weekly checks and Renovate start by hand (#2058) (#2067)
- Stop a push cancelling scheduled runs (#2072) (#2075)
- Replace the yanked pytest-timeout pin (#2077) (#2078)
- Date the paper by its own last change (#2080) (#2082)
- Correct the shipped CONTRIBUTING.md and remove dead marimo links (#2090, #2091) (#2093)
- Move CONTRIBUTING.md and CODE_OF_CONDUCT.md to docs/, where GitHub finds them (#2092) (#2094)
- Replace dead links in shipped files and correct stale file names in the docs (#2095, #2096) (#2097)
- Fail the release when its SBOM cannot be downloaded (#2103) (#2104)

### Documentation
- Remove the hand-kept dependency rationale page (#1978) (#1983)
- Refresh the template.yml examples and check the names they select (#2002) (#2010)
- Refresh the README's make help block and test it against the CLI (#1996) (#2013)
- Name the test that compares the CI profile copies (#2032) (#2035)
- Describe the GitLab pipelines that exist (#2047) (#2052)
- List only settings that have an effect (#2059) (#2068)
- Add ACCESSIBILITY.md and fix accidental headings (#2085) (#2087)
- Update the supported versions in SECURITY.md (#2084) (#2088)
- Remove the Demo page, which had no demo (#2086) (#2089)

### Dependencies
- *(deps)* Update renovate/renovate docker tag to v45.56.1 (#1986)
- *(deps)* Lock file maintenance (#1987)
- *(deps)* Bump rhiza-hooks from 2.0.1 to 2.1.0 (#2007)
- *(deps)* Move rhiza-task to 1.19.0 (#1999) (#2027)
- *(deps)* Update renovate/renovate docker tag to v45.57.0 (#2063)
- *(deps)* Update mcr.microsoft.com/devcontainers/python docker tag to v3.15 (#2062)
- *(deps)* Update ghcr.io/devcontainers/features/docker-in-docker docker tag to v4 (#2064)
- *(deps)* Update dependency @anthropic-ai/claude-code to v2.1.354 (#2060)
- *(deps)* Update dependency pip-licenses to v6 (#2061)
- *(deps)* Pin pytest-rhiza 0.9.0 (#2070)
- *(deps)* Move rhiza-task to 1.20.0 (#2071)
- *(deps)* Update dependency @anthropic-ai/claude-code to v2.1.357 (#2101)
- *(deps)* Update pre-commit hook zizmorcore/zizmor-pre-commit to v1.34.0 (#2102)

### Maintenance
- Cover conda_recipe.py's verify and main in process (#1979) (#1981)
- Remove the unused git_repo fixtures and their self-tests (#1976) (#1982)
- Run the publisher guards from rhiza-task (#1980) (#1985)
- Gate docs examples, complexity and local links in this repo (#1977) (#1984)
- Pin the tools the release and audit workflows download (#1988) (#1992)
- Split the release publisher tests by subject (#1991) (#1994)
- Run the weekly tasks with --strict and record the exemptions (#1990) (#1995)
- Stop branch pushes reporting a skipped CI gate (#2001) (#2006)
- Split the complexity-11 pin test and enforce the limit on tests/ in CI (#1998) (#2011)
- Split the inline CI planner into functions and check it statically (#2000) (#2012)
- Stop a merged pull request's late run cancelling main's (#2016) (#2022)
- Split the two test modules below maintainability rank A (#2018) (#2024)
- Drop the claim that the root config overrides update-readme-help (#2020) (#2026)
- Check the shipped shell scripts in make test (#2048) (#2053)
- Chore(deps)(deps): bump the github-actions group with 3 updates (#2069)
- Check all seven Go tools in the e2e suite (#2073) (#2076)
- Limit inline workflow scripts to 40 lines (#2074) (#2079)
- Limit shipped GitLab scripts to 40 lines (#2081) (#2083)
- Bump rhiza-task to 1.21.0 (#2100)
- Check without a model what quality reviews find by reading, and fix the false claims found (#2099)

## [1.18.0] - 2026-12-27

### New Features
- Support Python 3.15 (#1966)
- Support Python 3.11 again (#1973)

### Dependencies
- *(deps)* Lock file maintenance (#1970)
- *(deps)* Update renovate/renovate docker tag to v45.55.1 (#1969)
- *(deps)* Drop the notebook-only docs dependency group (#1971)
- *(deps)* Drop defusedxml and packaging from the test group (#1972)
- *(deps)* Move rhiza-task to 1.18.0 and drop the marimo-validate override (#1974)

### Maintenance
- Drop Python 3.11 support (#1967)

## [1.17.0] - 2026-12-23

### New Features
- *(bundles)* [**breaking**] Make conda support an opt-in github-conda bundle (#1963)

### Bug Fixes
- *(python-core)* Import modules below namespace packages (#1962) (#1964)

### Dependencies
- *(deps)* Update renovate/renovate docker tag to v45.49.6 (#1959)
- *(deps)* Lock file maintenance (#1960)

## [1.16.0] - 2026-12-23

### New Features
- *(bundles)* Add copyright and SPDX headers to the shipped Python files (#1955)
- *(bundles)* Add copyright and SPDX headers to every shipped file (#1956, #1957) (#1958)

### Bug Fixes
- *(book)* Drop the empty link on every code line (#1952) (#1954)

## [1.15.4] - 2026-12-22

### Bug Fixes
- *(gates)* Bring the shipped release scripts under typecheck, docs-coverage and coverage (#1933) (#1938)
- *(security)* Pin the images, grayskull and the Go index Scorecard flags (#1946)
- *(security)* Drop the vulnerable soupsieve from the grayskull lock (#1948)

### Documentation
- *(paper)* Describe rhiza as it is today (#1950)

### Dependencies
- *(deps)* Update pre-commit hook jebel-quant/rhiza-hooks to v2.0.1 (#1943)
- *(deps)* Update dependency rhiza-task to v1.17.1 (#1942)
- *(deps)* Update renovate/renovate docker tag to v45.44.5 (#1944)

### Maintenance
- *(release)* Bring the publisher validators below CC 11 (#1934) (#1936)
- Split the four C-ranked test blocks below CC 11 (#1935) (#1937)
- Chore(deps)(deps): bump the github-actions group with 5 updates (#1945)
- Fix the 13 remaining Code Quality findings (#1947)

## [1.15.3] - 2026-12-19

### Dependencies
- *(deps)* Update renovate/renovate docker tag to v45.38.0 (#1918)
- *(deps)* Update pre-commit hook betterleaks/betterleaks to v2 (#1919)
- *(deps)* Lock file maintenance (#1920)
- *(deps)* Update pre-commit hook shellcheck-py to v0.12.0.1 (#1917)
- *(deps)* Update dependency uv to v0.13.16 (#1922)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.13.16 (#1923)
- *(deps)* Update alpine docker tag to v3.25.1 (#1921)
- *(deps)* Update node.js to v26.15.1 (#1924)
- *(deps)* Update renovate/renovate docker tag to v45.43.8 (#1929)
- *(deps)* Lock file maintenance (#1930)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.14.0 (#1928)
- *(deps)* Update dependency uv to v0.14.0 (#1927)
- *(deps)* Update pre-commit hook betterleaks/betterleaks to v2.0.3 (#1926)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.17.8 (#1925)

### Maintenance
- Chore(deps)(deps): bump the github-actions group with 3 updates (#1916)

## [1.15.2] - 2026-12-12

### New Features
- Pin rhiza-hooks v2.0.0 and run check-template-lock-ref in the core bundles (#1896)

### Bug Fixes
- *(github-python)* Ship the conda recipe workflow only to Python projects (#1897) (#1900)
- *(docs)* Make README links and anchors resolve on the docs site (#1902)

### Dependencies
- *(deps)* Pin pytest-rhiza 0.8.0 (#1895)
- *(deps)* Update renovate/renovate docker tag to v45.17.1 (#1899)
- *(deps)* Update dependency rhiza-task to v1.15.0 (#1898)
- *(deps)* Update dependency rhiza-task to v1.16.0 (#1908)
- *(deps)* Combine #1905, #1906, #1907 and #1909 (#1913)

### Maintenance
- *(e2e)* Check that git runs the pre-commit hook, not where prek put it (#1901)
- Chore(deps)(deps): bump the github-actions group with 5 updates (#1903)
- Combine #1910, #1911 and #1912 (#1914)

## [1.15.1] - 2026-12-05

### Dependencies
- *(deps)* Batch open Renovate updates (#1892)

### Maintenance
- Drop check-makefile-targets from the python, go and rust core bundles (#1885)

## [1.15.0] - 2026-12-02

### New Features
- Weekly fleet report of every downstream consumer (#1851)
- *(release)* Build and SBOM every language layer through rhiza-task (#1847) (#1852)
- *(release)* Publish Rust crates to crates.io, opt-in (#1847) (#1854)
- *(ci)* Run CI, CodeQL and weekly in every language layer (#1847) (#1853)
- Rust-github-project and go-github-project profiles (#1847) (#1855)
- *(ci)* Run every CI gate with --strict (#1848) (#1859)
- *(book)* Build the book in every language layer (#1857) (#1858)
- List the changes between two releases that reach a bundle selection (#1850) (#1863)
- *(gitlab)* Run the GitLab pipeline in every language layer (#1856) (#1862)
- *(gitlab)* Layer-aware release and rust-/go-gitlab-project profiles (#1856) (#1865)

### Bug Fixes
- *(gitlab)* Run the quality gates with --strict too (#1848) (#1861)
- *(docker)* Move the uv builder image onto the shared uv pin (#1860)
- *(gitlab)* Run the release tag guard, and authenticate its API calls (#1864) (#1866)
- Run the doctests of every module in utils/ (#1867) (#1870)
- Use the # nosec B404  # reason form so bandit stops warning (#1878) (#1881)

### Documentation
- Describe the rhiza-task setup in two stale test docstrings (#1880) (#1882)

### Dependencies
- *(deps)* Update dependency uv to v0.13.12 (#1873)
- *(deps)* Update node.js to v26.14.0 (#1875)
- *(deps)* Update pre-commit hook crate-ci/typos to v1.53.0 (#1876)
- *(deps)* Update renovate/renovate docker tag to v45.12.0 (#1877)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.13.12 (#1874)
- *(deps)* Pin pytest-rhiza 0.7.2 so test_doctests measures every utils/ module (#1879) (#1883)

### Maintenance
- Chore(deps)(deps): bump the github-actions group with 2 updates (#1846)
- Resolve every requires closure through bundle_changes.resolve (#1868) (#1872)
- Bring every utils/ block below cyclomatic complexity 11 (#1869) (#1871)

## [1.14.3] - 2026-11-30

### Bug Fixes
- *(ci)* Guard pytest floors required by strict config (#1840)
- *(weekly)* Skip ruleset drift on private repos without rulesets (#1841)

### Documentation
- *(github)* Name the PAT secret GH_PAT in CONFIG.md, as the workflows read it (#1838)

### Dependencies
- *(deps)* Lock file maintenance (#1839)
- *(deps)* Update dependency pytest-rhiza to v0.7.1 (#1842)
- *(deps)* Update renovate/renovate docker tag to v45.5.1 (#1844)
- *(deps)* Update pre-commit hook python-jsonschema/check-jsonschema to v0.40.0 (#1843)

## [1.14.2] - 2026-11-27

### Bug Fixes
- *(ci)* Set persist-credentials explicitly and add job timeouts (#1826)
- *(python-core)* Make pytest strict about markers and xfail (#1832) (#1834)
- Bump rhiza-task to 1.12.0, make pytest config strict, and pin ty warnings as failures (#1832, #1833) (#1835)
- *(python-core)* Register the timeout marker so stress and hypothesis-test collect (#1836)

### Dependencies
- *(deps)* Lock file maintenance (#1830)

### Maintenance
- Audit workflows with zizmor as a CI-gated pre-commit hook (#1827)
- Chore(deps)(deps): bump ossf/scorecard-action (#1828)
- Spell-check the repo with a typos pre-commit hook (#1829)
- Freeze pre-commit hooks to commit SHAs and make Renovate wait 7 days (#1831)

## [1.14.1] - 2026-11-26

### Dependencies
- *(deps)* Update renovate/renovate docker tag to v44.263.5 (#1822)
- *(deps)* Update node.js to v26 (#1823)
- *(deps)* Update renovate/renovate docker tag to v45 (#1824)

## [1.14.0] - 2026-11-25

### New Features
- *(ci)* Let callers choose runners for tests and quality checks (#1784)
- *(weekly)* Audit the committed uv.lock for dependency advisories every week (#1804) (#1811)

### Bug Fixes
- *(scorecard)* Use published action image (#1785)
- *(tests)* Pass parametrize a list, not an itertools.product iterator (#1787) (#1788)
- *(github)* Pin shipped whole workflows to the live action SHAs and guard parity (#1786) (#1791)
- *(core)* Pin the uv the Makefile shim bootstraps and let Renovate move it (#1797) (#1801)
- *(gitlab)* Pin the shipped GitLab job images to exact versions and digests (#1814) (#1815)
- *(ci)* Require E2E gate on main and fail it on a cancelled layer (#1813) (#1816)
- *(ci)* Put every uv pin under one Renovate manager and align them on 0.13.10 (#1818) (#1819)
- *(ci)* Add a weekly ruleset-drift check and align the committed ruleset with the live one (#1817) (#1820)

### Documentation
- *(architecture)* Point CodeArtifact tracking at #1745, not closed #1732 (#1778)
- Restructure CLAUDE.md into current-state guidance, move history to docs (#1793) (#1794)
- Point pyproject's interrogate and mypy comments at rhiza-task, not python.mk (#1796) (#1799)
- Drop the last python.mk and DOCSTRING_FOLDERS references from pyproject.toml (#1796) (#1803)

### Dependencies
- *(deps)* Limit consumer dependency updates to pyproject.toml (#1780)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.17.6 (#1781)
- *(deps)* Update pre-commit hook igorshubovych/markdownlint-cli to v0.50.1 (#1783)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.13.9 (#1782)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.13.10 (#1789)
- *(deps)* Update dependency plotly to >=7,<7.3 (#1790)
- *(deps)* Lock file maintenance (#1792)

### Maintenance
- *(renovate)* Stop bumping the Dockerfile's PYTHON_VERSION fallback (#1779)
- Split the E/D-rated release and setup tests into one test per property (#1798) (#1802)
- Replace vacuous TestMakefileFragments with a guard that no bundle ships a .mk (#1795) (#1800)
- *(ci)* Define the consumer-setup guard once and alias it into every job (#1806) (#1808)
- Split the 31 C-ranked tests into one test per property (#1807) (#1809)
- Bump rhiza-task to 1.11.0 and drop the deptry name map it made redundant (#1805) (#1812)

## [1.13.0] - 2026-11-24

### New Features
- *(release)* Retry conda recipe generation without republishing (#1746) (#1761)
- *(ci)* Extend CI profiles to optional workflows and the branch-protection ruleset (#1744) (#1760)

### Bug Fixes
- *(ci)* Pass template expressions to run blocks via env (#1776)

### Dependencies
- *(deps)* Lock file maintenance (#1762)
- *(deps)* Combine Renovate pre-commit hook updates (#1772)
- *(deps)* Lock file maintenance (#1774)

### Maintenance
- Chore(deps)(deps): bump the github-actions group with 7 updates (#1763)
- Chore(deps)(deps): bump the github-actions group with 3 updates (#1773)
- Chore(deps)(deps): bump the github-actions group with 8 updates (#1775)

## [1.12.0] - 2026-11-08

### New Features
- *(github)* Daily workflow that syncs to the latest template release (#1733)
- *(ci)* Prototype supported CI profiles (#1747)
- *(release)* Validate distributions with dist-check before publishing (#1755)

### Bug Fixes
- *(deps)* Bump rhiza-task to v1.9.1 for pytest 9.2 compatible pytest-benchmark (#1749)
- *(dependabot)* Set versioning-strategy increase-if-necessary for uv (#1751)
- *(docker)* Quote the GH_PAT placeholder so DOCKER.md's fence parses (#1753)
- Download tectonic through the GitHub API, not the releases/download redirector (#1754)
- *(pre-commit)* Install shellcheck from the PyPI wheel, not by building shellcheck-py (#1756)
- *(release)* Generate the conda recipe for the tagged version and verify it against PyPI (#1746) (#1757)

### Dependencies
- *(deps)* Lock file maintenance (#1740)
- *(deps)* Lock file maintenance (#1748)

### Maintenance
- Chore(deps-dev)(deps-dev): bump pandas (#1741)
- Chore(deps)(deps): bump the github-actions group with 9 updates (#1742)
- Chore(deps)(deps): bump the github-actions group with 3 updates (#1750)
- Chore(deps)(deps): bump taiki-e/install-action (#1752)
- Merge release/v1.11.x back into main

### Other Changes
- Merge pull request #1758 from Jebel-Quant/chore/merge-back-v1.11.1

## [1.11.1] - 2026-11-03

Maintenance release cut from `v1.11.0`, carrying only the fix below.

### Bug Fixes
- *(deps)* Bump rhiza-task to v1.9.1 for pytest 9.2 compatible pytest-benchmark (#1749)

## [1.11.0] - 2026-10-24

### Dependencies
- *(deps)* Lock file maintenance (#1734)

### Maintenance
- Chore(deps)(deps): bump the github-actions group with 5 updates (#1736)

### Other Changes
- Add provider-neutral private dependency setup to reusable workflows (#1737)

## [1.10.0] - 2026-10-15

### New Features
- Make release publishing extensible with PyPI defaults (#1694)

### Bug Fixes
- *(github)* SHA-pin and harden the shipped rhiza_release.yml (#1718)

### Documentation
- Write README examples as pycon doctests (#1711)
- Describe the retired make layer in CLAUDE.md as history (#1714) (#1717)

### Dependencies
- *(deps)* Lock file maintenance (#1704)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.16.9 (#1706)
- *(deps)* Update pre-commit hook jebel-quant/rhiza-hooks to v1.3.1 (#1708)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.12.20 (#1707)
- *(deps)* Update pre-commit hook python-jsonschema/check-jsonschema to v0.38.2 (#1709)
- *(deps)* Update dependency rhiza-task to v1.8.1 (#1710)
- *(deps)* Update pytest-rhiza to v0.7.0 (#1712)
- *(deps)* Update pre-commit hook betterleaks/betterleaks to v1.9.0 (#1720)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.12.21 (#1719)
- *(deps)* Lock file maintenance (#1721)
- *(deps)* Lock file maintenance (#1723)
- *(deps)* Lock file maintenance (#1726)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.17.0 (#1729)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.13.1 (#1730)

### Maintenance
- Chore(deps)(deps): bump the github-actions group with 5 updates (#1705)
- Drop the obsolete RHIZA_DOCTEST_FOLDERS export from rhiza-test (#1715) (#1716)
- Chore(deps)(deps): bump the github-actions group with 2 updates (#1724)
- Chore(deps)(deps): bump the github-actions group with 9 updates (#1728)

### Other Changes
- Add opt-in consumer setup to the reusable book workflow (#1725)

## [1.9.0] - 2026-09-27

### New Features
- *(github)* Ship a pull request template (#1695)

### Bug Fixes
- *(ci)* Retry link-check once, so a transient 5xx cannot fail the weekly run (#1683)
- *(github)* Forward GH_PAT and UV_EXTRA_INDEX_URL to reusable workflows by name (#1690)
- *(docker)* Pass GH_PAT and UV_EXTRA_INDEX_URL into the image build as BuildKit secrets (#1692)
- *(book)* Fail early with a clear message when there is no root mkdocs.yml (#1700)
- *(release)* Retry grayskull on a missing recipe, not on its exit code (#1702)

### Dependencies
- *(deps)* Lock file maintenance (#1688)
- *(deps)* Lock file maintenance (#1696)

### Maintenance
- Chore(deps)(deps): bump the github-actions group with 5 updates (#1684)
- Chore(deps)(deps): bump the github-actions group with 5 updates (#1693)
- Chore(deps)(deps): bump the github-actions group with 6 updates (#1698)
- Chore(deps-dev)(deps-dev): bump plotly in the python-dependencies group (#1697)

### Other Changes
- Fix `deploy-pages: false` being ignored by reusable book workflow (#1678)

## [1.8.0] - 2026-09-07

### New Features
- Derive rhiza's own version from the git tag (#1681)

### Documentation
- Record dynamic versioning as a second legal shape for python-core (#1679)

### Dependencies
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.16.6 (#1671)
- *(deps)* Lock file maintenance (#1673)
- *(deps)* Update pre-commit hook igorshubovych/markdownlint-cli to v0.49.1 (#1672)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.12.10 (#1675)
- *(deps)* Lock file maintenance (#1676)
- *(deps)* Update rhiza-task to v1.7.0 and pytest-rhiza to v0.6.0 (#1680)

## [1.7.3] - 2026-09-04

### Dependencies
- *(deps)* Update rhiza-task to v1.6.0, closing #1666, #1667 and #1668 (#1669)

## [1.7.2] - 2026-09-02

### Bug Fixes
- Stop the docker job failing on the Dockerfile the template ships (#1651) (#1658)

### Dependencies
- *(deps)* Lock file maintenance (#1655)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.12.7 (#1657)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.16.5 (#1656)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.12.9 (#1662)
- *(deps)* Update dependency rhiza-task to v1.5.0 (#1663)

### Maintenance
- Chore(deps)(deps): bump the github-actions group with 6 updates (#1661)

### Other Changes
- [WIP] Add artifact-only deployment option for book workflow (#1660)
- Update .pre-commit-config.yaml (#1664)

## [1.7.1] - 2026-08-27

### Dependencies
- *(deps)* Update dependency rhiza-task to v1.4.1 (#1652)

### Other Changes
- Add logo and favicon to mkdocs configuration (#1650)

## [1.7.0] - 2026-08-26

### New Features
- A working seam for native binary dependencies (#1629)
- Stop syncing the generic developer docs, and the bundles that only held them (#1644)

### Bug Fixes
- Run the setup-hook e2e in CI, and guard against a module running nowhere (#1640)
- Deploy the Dockerfile to docker/, where both its consumers look (#1642)
- Serve the logo from the docs site instead of syncing it (#1643)

### Documentation
- Correct three false claims in mkdocs-base.yml's header, and guard them (#1633) (#1647)

### Dependencies
- *(deps)* Update dependency plotly to v7 (#1648)
- *(deps)* Update dependency pytest-rhiza to v0.5.0 (#1594)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.12.6 (#1593)

### Maintenance
- Chore(deps)(deps): bump the github-actions group across 1 directory with 6 updates (#1630)

### Other Changes
- Feat/local setup hook (#1639)

## [1.6.0] - 2026-08-24

### New Features
- Make rhiza_paper call the rhiza-task, and publish the PDF on the paper branch (#1623)
- Give the paper branch a README explaining what it is (#1626)

### Bug Fixes
- Build the paper in the book workflow, and check the nav actually resolves (#1624)
- Make the compiled paper reproducible, so the branch records revisions not runs (#1627)
- Stop the changelog dropping a commit that merely mentions the CI-skip marker

### Other Changes
- Enforce non-empty benchmark input invariant for live benchmark workflow (#1625)

## [1.5.2] - 2026-08-24

### New Features
- Move the RHIZA_TASK pin to rhiza-task 1.3.1 (#1619)

### Bug Fixes
- Quote validate-pyproject rev so pre-commit accepts it (#1608)
- Make the benchmark gate measure something, and stop its scaffolding breaking it (#1617)

### Documentation
- Retire rhiza-cli from the docs, shorten the README, and rewrite the two guides built on the make layer (#1609)
- Link every page from the nav, and stop documenting the retired make layer (#1615)

### Dependencies
- *(deps)* Lock file maintenance (#1621)

## [1.5.1] - 2026-08-22

### Bug Fixes
- *(ci)* Check out LFS content in the jobs that run project code (#1606)

## [1.5.0] - 2026-08-22

### New Features
- Stop offering mutation testing in the rhiza ecosystem (#1492) (#1600)
- Enforce template ownership with check-managed-files in all three layers (#1462) (#1601)
- Tag shipped hooks with prek groups for subset execution (#1602)

### Bug Fixes
- Revive two silently inert guards, and watch the pin that ages (#1585)
- Stop a failed conda job stranding the GitHub release as a draft (#1591)
- Link the compiled paper from the book, and guard the two ways it goes missing (#1598)
- Stop rhiza_paper pushing to a paper branch, which no repo with a paper/* branch can do (#1494) (#1603)

### Documentation
- Drop the last marimushka mentions (#1575)

### Dependencies
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.16.4 (#1592)
- *(deps)* Batch the six open renovate updates (#1599)
- *(deps)* Bump rhiza-hooks to v1.3.0, tagging the generated make-help fence (#1589) (#1604)

### Maintenance
- Retire the fuzzing workflow and the GitHub issue/discussion templates (#1568)
- Remove the Docker-backed GitLab check and its make target (#1569)
- Move the mother-repo targets to local.mk, closing the Makefile (#1571)
- Retire the mutation workflow (#1572)
- Ship the root .gitignore as core's (#1574)
- Ship the Makefile front door as core's (#1576)
- Bump pytest-rhiza to 0.3.0, and revive the pin's Renovate manager (#1579)
- Bump rhiza-task to 1.1.0, and de-fragilise the tests that read it (#1580)
- One reader for the task registry, with the control it was missing (#1586)
- Enforce the two suite invariants that were holding by convention (#1590)

### Other Changes
- Delete bundles/github/.github/ISSUE_TEMPLATE directory (#1567)
- Delete bundles/github/.github/DISCUSSION_TEMPLATE directory (#1566)
- Update .gitignore to refine ignored files (#1570)
- Refactor/close the shim (#1573)

## [1.4.2] - 2026-08-19

### Maintenance
- Bump rhiza-task to 0.3.1, retiring two mother-repo workarounds (#1564)

## [1.4.1] - 2026-08-19

### Bug Fixes
- *(ci)* Reach the gates through the rhiza-task CLI, not through make (#1562)

## [1.4.0] - 2026-08-19

### Bug Fixes
- *(marimo)* Read MARIMO_FOLDER from rhiza-task, not from make's namespace (#1553)

### Maintenance
- Retire core's .rhiza/.env, point settings at [tool.rhiza-task] (#1555)
- Migrate this repo to the rhiza-task shim, retiring its own make layer (#1556)
- Stop shipping the make layer; keep the five fragments with no CLI task (#1557)
- Retire the last five make fragments, and the folder with them (#1559)
- Remove the .clusterfuzzlite config, which had no harness to build (#1560)

## [1.3.4] - 2026-08-18

### New Features
- Deliver the rhiza checks as pytest-rhiza instead of syncing .rhiza/tests (#1540) (#1547)

### Bug Fixes
- Make the mother repo's own static gates measure something (#1505, #1506, #1507, #1508) (#1510)
- Close the four quality findings (#1511, #1512, #1513, #1514) (#1515)
- Close the six quality findings (#1516, #1517, #1518, #1519, #1520, #1521) (#1522)
- Wire rhiza-test into CI and correct the coverage note (#1523, #1525, #1526) (#1527)
- Close the five quality findings (#1528, #1529, #1530, #1531, #1532) (#1533)
- Make gate scope independent of local.mk, and rescope the interrogate hook (#1534, #1535) (#1536)
- *(ci)* Read the OS matrix from rhiza-task, not from .rhiza/rhiza.mk (#1546)

### Dependencies
- *(deps)* Lock file maintenance (#1538)

### Maintenance
- *(bandit)* Give the scope test a positive control and check both configs (#1504)
- Chore(deps)(deps): bump the github-actions group with 6 updates (#1543)
- Drop .rhiza/assets and retire .rhiza/completions from core (#1549)

### Other Changes
- Delete .github/pull_request_template.md (#1550)
- Delete bundles/github/.github/pull_request_template.md (#1551)

## [1.3.3] - 2026-08-11

### Bug Fixes
- *(python)* The licence gate has never failed on GPL (#1491)
- *(ci)* Bump BAIPP to v3.0.1 so the matrix survives metadata 2.5 (#1497)
- *(bandit)* Move the scan scope into .bandit, where every runner can see it (#1502)

### Dependencies
- *(deps)* Lock file maintenance (#1495)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.16.2 (#1498)
- *(deps)* Update pre-commit hook betterleaks/betterleaks to v1.7.4 (#1500)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.12.3 (#1499)
- *(deps)* Update pre-commit hook python-jsonschema/check-jsonschema to v0.38.0 (#1501)

### Maintenance
- Chore(deps)(deps): bump the github-actions group with 8 updates (#1496)

### Other Changes
- Update TESTS.md (#1490)

## [1.3.2] - 2026-08-04

### New Features
- *(doctor)* Catch a cargo that is not rustup-managed (#1481)

### Bug Fixes
- *(core)* Deliver .rhiza/tests to the Rust and Go layers (#1470)
- *(python-core)* Own the gates `all` names, and move semgrep's config to core (#1477)
- Unify the unused-deps gate name, and stop a fresh Python repo's test gate being vacuous (#1479)
- *(deps)* Bump rhiza-hooks to v1.1.0 and enable the Rust/Go consistency hooks (#1482)
- *(devcontainer)* Stop defaulting UV_SYNC_ARGS to a `lint` group (#1486)
- *(hooks)* Pin prek's config in the installed git shim, not just in `fmt` (#1488)
- *(changelog)* Stop the skip rule eating dependency bumps

### Dependencies
- *(deps)* Prune [dependency-groups] to what the environment actually needs (#1484)
- *(deps)* Bump rhiza-hooks to v1.2.0 and correct the disabled-hook comments (#1487)

### Maintenance
- *(core)* Own the rhiza-test runner and the neutral README tests (#1473)
- Run the hooks with prek instead of pre-commit (#1478)
- Chore(deps)(deps): bump the github-actions group with 7 updates (#1485)

## [1.3.1] - 2026-08-03

### Bug Fixes
- *(go-core)* Ship a test so a fresh Go repo's test gate is not vacuous (#1467)
- *(rust-core)* Stop cargo-tools assuming the cargo bin dir is on PATH (#1468)

### Dependencies
- *(deps)* Lock file maintenance (#1463)

## [1.3.0] - 2026-08-02

### New Features
- *(rust)* Add the rust-core language layer and a rust-local profile (#1450)
- *(go)* Add the go-core language layer and a go-local profile (#1452)

### Bug Fixes
- *(release)* Guard the release path and fix the downstream ruleset (#1461)

### Dependencies
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.16.1 (#1457)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.12.1 (#1458)
- *(deps)* Update pre-commit hook jebel-quant/rhiza-hooks to v0.7.1 (#1460)
- *(deps)* Update gcr.io/oss-fuzz-base/base-builder-python docker digest to 6b2b3a7 (#1456)
- *(deps)* Update pre-commit hook betterleaks/betterleaks to v1.7.3 (#1459)

### Maintenance
- *(core)* Split the language layer out of core (#1449)
- *(rust)* Cover the rust-core layer and revive the pre-commit guard (#1451)
- *(e2e)* Run every language layer's gates against a real project (#1455)

## [1.2.5] - 2026-07-30

### Maintenance
- *(github)* Consume configure-git-auth from jebel-quant/actions (#1447)

## [1.2.4] - 2026-07-29

### Bug Fixes
- *(github)* Reference own composite action by local path (#1446)

## [1.2.3] - 2026-07-29

### Dependencies
- *(deps)* Lock file maintenance (#1435)
- *(deps)* Update pre-commit hook betterleaks/betterleaks to v1.7.2 (#1444)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.12.0 (#1443)
- *(deps)* Lock file maintenance (#1445)
- *(deps)* Update gcr.io/oss-fuzz-base/base-builder-python docker digest to 485af05 (#1441)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.16.0 (#1442)

### Maintenance
- Chore(deps)(deps): bump the github-actions group with 7 updates (#1431)
- *(pyproject)* Declare explicit Python version classifiers (#1434)
- Chore(deps-dev)(deps-dev): bump ty in the python-dependencies group (#1436)
- Chore(deps)(deps): bump the github-actions group with 6 updates (#1437)
- Declare every version location for bump-my-version

### Other Changes
- Stop pinning Ruff target-version to py311 in synced template (#1439)

## [1.2.2] - 2026-07-20

### Documentation
- Add generated stats dashboard (#1427)

### Dependencies
- *(deps)* Update gcr.io/oss-fuzz-base/base-builder-python docker digest to 5a4612c (#1421)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.15.22 (#1422)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.11.29 (#1423)
- *(deps)* Update dependency typer to v0.27.0 (#1425)
- *(deps)* Lock file maintenance (#1426)
- *(deps)* Lock file maintenance (#1428)

### Maintenance
- Stop requiring deprecated License classifier (#1429)
- Forbid deprecated License classifier in pyproject (#1430)

### Other Changes
- Delete .rhiza/make.d/releasing.mk (#1419)

## [1.2.1] - 2026-07-17

### Maintenance
- Bump rhiza self-reference workflow and action pins to v1.2.1

## [1.2.0] - 2026-07-16

### New Features
- *(bundles)* Remove the claude bundle and its slash commands (#1396)

### Bug Fixes
- Dockerfile CMD, CHANGELOG duplicate, lazy test sources, NPX guard, git init commit, regex escape (#1395)

### Dependencies
- *(deps)* Lock file maintenance (#1402)
- *(deps)* Update dependency typer to v0.26.8 (#1407)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.11.28 (#1405)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.15.21 (#1404)
- *(deps)* Update dependency mypy to v2.3.0 (#1406)

### Maintenance
- Remove the automated rhiza_sync feature (sync is now manual) (#1403)
- Chore(deps)(deps): bump the github-actions group with 6 updates (#1409)
- De-CLI make sync/validate — drop the rhiza-cli dependency (#1408)
- Drop make bump/release targets — releasing moves to rhiza-claude /release (#1411)
- Derive reusable Python matrix from BAIPP classifiers (#1414)
- Remove rhiza-tools usage from make.d (suppression-audit, pip-audit, analyze-benchmarks) (#1416)
- Remove all rhiza-tools usage from the template (#1415)

### Other Changes
- Fix for Module is imported more than once (#1397)
- Fix for Module is imported more than once (#1398)
- Fix latent helper hazards and harden dogfood linking path (#1399)
- Apply suggested fix to tests/bundles/test_bundle_combinations.py from Copilot Autofix (#1400)
- Potential fix for 1 code quality finding (#1401)
- Pin required checks to GitHub Actions and protect v* tags (#1410)

## [1.1.3] - 2026-07-10

### New Features
- *(make)* Add install-completions target (#1391)
- *(bundles)* Drop claude bundle from local/github-project/gitlab-project profiles (#1392)

### Bug Fixes
- Repair stale uv Docker image tags (gitlab + docker bundles) (#1393)

### Maintenance
- *(gitlab)* Validate GitLab CI templates without a GitLab host (#1394)

### Other Changes
- Bump version 1.1.2 → 1.1.3

## [1.1.2] - 2026-07-10

### New Features
- *(bundles)* Extract Claude Code commands into a dedicated `claude` bundle (#1386)

### Bug Fixes
- *(tests)* Standardize git_repo fixture on main; stop syncing its self-test downstream (#1390)

### Maintenance
- Relocate LFS doc into the book + dedup Makefile fragments (#1385)
- Drop mother-repo-only dogfood symlink guard from reusable CI (#1387)
- Stop shipping the git_repo fixture in the tests bundle (#1389)

### Other Changes
- Bump version 1.1.1 → 1.1.2

## [1.1.1] - 2026-07-09

### Bug Fixes
- Self-provision ty/mypy in typecheck + harmonize GitLab CI (#1381) (#1382)

### Maintenance
- *(gitlab-ci)* Single-source uv image, cross-job caching, drop dead template (#1383) (#1384)

### Other Changes
- Bump version 1.1.0 → 1.1.1

## [1.1.0] - 2026-07-09

### Maintenance
- Remove .rhiza/utils; delegate pip-audit & suppression-audit to rhiza-tools (#1378)
- Move rhiza-managed template tests out of the shipped bundle into tests/ (#1379)
- Remove .rhiza/requirements; provision tooling on the fly (#1380)

### Other Changes
- Bump version 1.0.3 → 1.1.0

## [1.0.3] - 2026-07-08

### Maintenance
- Dogfood bundles via symlinks instead of byte-identical copies (#1357)
- *(bundles)* Guard dogfood symlink invariant + CI drift check (#1371)
- Eliminate C-ranked complexity blocks; document mother-repo coverage (#1372, #1373) (#1374)
- Chore(deps)(deps): bump the github-actions group with 5 updates (#1375)

### Other Changes
- Add opt-in quality-review bundles: advisory Claude design review on PRs/MRs (GitHub + GitLab) (#1376)
- Bump version 1.0.2 → 1.0.3

## [1.0.2] - 2026-07-06

### Bug Fixes
- *(tests)* Reword dry-run docstring in test_releasing_targets (#1358)
- *(release)* Retry grayskull while PyPI metadata propagates (#1363)

### Dependencies
- *(deps)* Lock file maintenance (#1364)
- *(deps)* Update pre-commit hook betterleaks/betterleaks to v1.6.1 (#1367)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.11.26 (#1366)
- *(deps)* Update gcr.io/oss-fuzz-base/base-builder-python docker digest to 6768b69 (#1365)
- *(deps)* Update pre-commit hook python-jsonschema/check-jsonschema to v0.37.4 (#1368)

### Other Changes
- Add TYPECHECKER option to run ty or mypy instead of both (#1360)
- Add vscode bundle for recommended extensions and editor settings (#1362)
- Bump version 1.0.1 → 1.0.2

## [1.0.1] - 2026-06-30

### Bug Fixes
- *(ci)* Tolerate cancelled matrix legs in CI gate (#1332)

### Documentation
- *(rhiza_quality)* Offer to file findings as tracker issues (#1337)
- *(rhiza_quality)* Make the issue-filing prompt a multi-select menu (#1338)
- Add bundle taxonomy + CI enforcement references, document Makefile loading (#1344)
- Correct GitLab-CI claim in CLAUDE.md (#1345) (#1346)
- Add hyperlinks for MkDocs and zensical in CLAUDE.md (#1349)

### Dependencies
- *(deps)* Lock file maintenance (#1331)

### Maintenance
- Replace conftest sys.path hack + re-exports with pytest pythonpath (#1352)
- Chore(deps)(deps): bump the github-actions group with 4 updates (#1356)

### Other Changes
- Test benchmark + devcontainer bundles; stop install dependency churn (#1336)
- Potential fixes for 2 code quality findings (#1351)
- Apply suggested fix to CLAUDE.md from Copilot Autofix (#1353)
- Potential fixes for 3 code quality findings (#1354)
- Fix for Commented-out code (#1348)
- Potential fix for 1 code quality finding (#1355)
- Bump version 1.0.0 → 1.0.1

## [1.0.0] - 2026-06-28

### Other Changes
- Bump version 0.19.9 → 1.0.0

## [0.19.9] - 2026-06-28

### Maintenance
- *(explain-bundles)* Relocate explain_bundles.py + its test out of the synced bundles (#1329)

### Other Changes
- Move explain_bundles to top-level utils; slim pyproject dependency groups (#1330)
- Bump version 0.19.8 → 0.19.9

## [0.19.8] - 2026-06-28

### Maintenance
- *(deptry)* Exclude .rhiza/utils & .rhiza/tests from deptry; declare deps via PEP 723 (#1328)

### Other Changes
- Bump version 0.19.7 → 0.19.8

## [0.19.7] - 2026-06-27

### Bug Fixes
- *(deptry)* Widen scan to .rhiza/utils and .rhiza/tests (#1306) (#1312)

### Documentation
- *(quality)* Refresh stale rhiza_quality prose and harden the skill (#1303)

### Dependencies
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.11.25 (#1305)
- *(deps)* Update gcr.io/oss-fuzz-base/base-builder-python docker digest to 3b846e1 (#1319)
- *(deps)* Update dependency packaging to v26 (#1320)

### Maintenance
- *(rhiza-utils)* Enforce a coverage floor on .rhiza/utils in rhiza-test (#1304)
- *(bundles)* Hygiene tests for platform-overlay bundle stubs (#1313)
- *(workflow-hygiene)* Assert reusable-workflow callers carry no concurrency block (#1311)
- *(rhiza-utils)* Cover last 3 uncovered .rhiza/utils lines (#1314)
- *(rhiza-utils)* Split suppression_audit into parse vs. report modules (#1315)
- *(suppression-audit)* Drop orchestrator's private re-export shim (#1318)
- *(rhiza_ci)* Add CI gate roll-up job for branch protection (#1321)
- *(rhiza_ci)* Gate lowest-deps in the CI roll-up (#1322)
- *(docs,presentation)* Gate README bundle list and exercise Marp targets (#1323)
- *(paper,docker,marimo)* Add dedicated make-target integration tests (#1324)
- *(quality,releasing)* Smoke-test semgrep, todos, changelog, release-status (#1325)
- *(test-mk)* Smoke-test benchmark, stress, hypothesis-test, mutation, test-pyproject, all (#1326)
- *(test-mk)* Drop dead coverage-badge .PHONY entry, guard against recurrence (#1327)

### Other Changes
- Bump version 0.19.6 → 0.19.7

## [0.19.6] - 2026-06-27

### New Features
- *(core)* Ship rhiza_release slash command via core bundle (#1298)

### Bug Fixes
- *(release)* Add PUSH=1 passthrough so non-interactive cuts push the tag (#1288)
- *(paper)* Stop tracking docs/paper/rhiza.pdf (#1296)

### Dependencies
- *(deps)* Update gcr.io/oss-fuzz-base/base-builder-python docker digest to e0e18de (#1289)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.15.20 (#1290)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.11.24 (#1291)
- *(deps)* Update pre-commit hook jebel-quant/rhiza-hooks to v0.7.0 (#1292)
- *(deps)* Update pre-commit hook betterleaks/betterleaks to v1.6.0 (#1300)
- *(deps)* Update gcr.io/oss-fuzz-base/base-builder-python docker digest to c9b2709 (#1299)

### Maintenance
- *(gh-aw)* Completely remove the gh-aw bundle (#1293)
- Chore(deps)(deps): bump jebel-quant/rhiza in the github-actions group (#1295)
- Chore(deps-dev)(deps-dev): bump the python-dependencies group with 2 updates (#1294)

### Other Changes
- Bump version 0.19.5 → 0.19.6

## [0.19.5] - 2026-06-24

### New Features
- *(github)* Add .github/rulesets to the github bundle (#1286)
- *(release)* Add rhiza_release command and BUMP=major|minor|patch passthrough (#1287)

### Bug Fixes
- *(bundles)* Move github.mk to the github bundle to match its test (#1276)

### Documentation
- *(utils)* Enrich .rhiza/utils docstrings with args/returns/examples (#1279) (#1281)

### Maintenance
- *(github)* Assert github targets emit their gh commands, cover all seven (#1280)
- *(gh-aw)* Add compiler-free lock-file freshness check (#1282)
- Chore(deps)(deps): bump the github-actions group with 2 updates (#1283)
- Chore(deps-dev)(deps-dev): bump ruff in the python-dependencies group (#1284)
- Chore(deps)(deps): bump actions/setup-python in the github-actions group (#1285)

### Other Changes
- Bump version 0.19.4 → 0.19.5

## [0.19.4] - 2026-06-22

### New Features
- *(book)* Build on every commit, deploy to Pages only from default branch (#1260)

### Bug Fixes
- *(make)* Skip worktree/current branches in clean branch-prune (#1258)
- *(test)* Make parallel test teardown robust to xdist/report races (#1266)
- *(pre-commit)* Pin node to 24.12.0 so npm hooks survive odd node releases (#1271)

### Dependencies
- *(deps)* Combined renovate dependency updates (#1265)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.15.18 (#1269)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.11.23 (#1270)
- *(deps)* Lock file maintenance (#1275)

### Maintenance
- *(api)* Coverage-gate API tests tolerate a downstream override (#1259)
- *(deptry)* Accumulate scan folders via DEPTRY_FOLDERS variables (#1261)
- Migrate class-scoped fixtures to classmethods and guard node pin (#1274)

### Other Changes
- Bump version 0.19.3 → 0.19.4

## [0.19.3] - 2026-06-16

### Bug Fixes
- *(scorecard)* Keep id-token/security-events write at job level only (#1255)

### Other Changes
- Bump version 0.19.2 → 0.19.3

## [0.19.2] - 2026-06-16

### Bug Fixes
- *(paper)* Point GitHub paper workflow at docs/paper, matching paper.mk and GitLab (#1249)
- *(fuzzing)* Scope security-events:write to job level (#1250)
- *(scorecard)* Match reusable workflow top-level permissions to its job (#1251)
- *(gh-aw)* Recompile lock files for gh-aw v0.79.8 (#1254)

### Maintenance
- Chore(deps-dev)(deps-dev): bump hypothesis (#1252)
- Chore(deps)(deps): bump the github-actions group with 4 updates (#1253)

### Other Changes
- Skip fuzzing when the repo has no .clusterfuzzlite/ config (#1246)
- Rename Claude commands to rhiza_* and drop PUBLISH_COMPANION_BOOK toggle (#1248)
- Bump version 0.19.1 → 0.19.2

## [0.19.1] - 2026-06-15

### Dependencies
- *(deps)* Lock file maintenance (#1243)

### Other Changes
- Switch pre-commit secret scanner from gitleaks to betterleaks (#1242)
- Repair reusable-workflow caller stubs (concurrency deadlock + mutation perms) (#1244)
- Bump version 0.19.0 → 0.19.1

## [0.19.0] - 2026-06-14

### New Features
- *(github-tests)* Add opt-in mutation-testing workflow (#1198)
- *(github)* Stub remaining rhiza_* workflows and auto-pin stub versions (#1202)

### Dependencies
- *(deps)* Update pre-commit hook jebel-quant/rhiza-hooks to v0.6.2 (#1239)

### Maintenance
- Install all extras in the lowest-deps compatibility job (#1199)
- Enforce mutation testing gate on pull requests (#1209)

### Other Changes
- Document `Private :: Do Not Upload` as release workflow PyPI kill-switch (#1194)
- Document classifier-driven CI Python matrix source of truth (#1195)
- Sync `cliff.toml` downstream and improve changelog signal quality (#1196)
- Disable noisy pytest live logging by default in shipped tests template (#1197)
- Enable Ruff ANN coverage in shipped template config (#1201)
- Add clean-tree verification to reusable CI test job (#1211)
- Publish computed mutation-score badge from `rhiza_mutation.yml` (#1210)
- Add /quality slash command for running quality gates (#1212)
- Add strict mypy as a second typecheck cross-check (#1208)
- Streamline release: single always-bumping `make release` (#1203)
- Revisit release: collapse publish into release, drop redundant changelog job, bump rhiza-tools floor (#1213)
- Add README/bundle sync test and template-bundles schema validation (#1216, #1217) (#1218)
- Add direct unit coverage for utility scripts (#1223)
- Gate docstring coverage for `.rhiza/utils` in pre-commit and `docs-coverage` (#1224)
- Restore typecheck + docs-coverage in /quality command (#1227)
- Make `security` fail closed on missing `src` (#1226)
- Rename the /quality command to /rhiza (#1229)
- Sign releases: stage SBOM Sigstore attestation as a release signature asset (#1231)
- Silence deptry "Assuming module name" warnings via package_module_name_map (#1233)
- Move synced utils' tests into .rhiza/tests so they travel downstream (#1230)
- Skip pre-commit hook install when core.hooksPath is set (#1234)
- Move fuzz harnesses from root fuzz/ to tests/fuzz/ (#1232)
- Extend docs-coverage to the test packages (tests/, .rhiza/tests/) (#1235)
- Add rhiza-test and validate gates to the /rhiza command (#1236)
- Remove make validate from the /rhiza command (#1237)
- Fix validation job failure by updating typecheck dry-run assertions (#1228)
- Ship a downstream /rhiza quality command in the core bundle (#1238)
- Strip SLSA provenance from dist/ before PyPI publish (#1240)
- Bump version 0.18.10 → 0.19.0

## [0.18.10] - 2026-06-12

### New Features
- Add cliff.toml, make changelog target, PR + discussion templates (#1166)

### Bug Fixes
- *(make)* Sync bundles/core/.rhiza/rhiza.mk with root ci-os-matrix recipe change (#1171)
- Catch IndentationError in suppression_audit scan_file to prevent fuzzer crash (#1177)

### Documentation
- Fix dead links, stale bundle docs, and add missing CONFIG.md (#1147)
- Gate prose-level drift and remove Last Updated stamps (#1154)
- Add 'Why not copier/cruft' design rationale (#1162)

### Dependencies
- *(deps)* Update jebel-quant/rhiza action to v0.18.9 (#1173)
- *(deps)* Lock file maintenance (#1175)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.15.17 (#1181)
- *(deps)* Combine Renovate updates #1182–#1187 (binary merge) (#1188)

### Maintenance
- Add concurrency groups and enforce precise action pinning (#1148)
- Commit gh-aw compiled lock files and enforce them in CI (#1161)

### Other Changes
- Add gitleaks, remove piped installers, widen shellcheck (#1149)
- Cache shell-completion targets and add a Windows/WSL quick-start (#1155)
- Enable ruff A/ARG/BLE/PIE, gate duplicate make targets, add bundle checklist (#1160)
- Correct SECURITY.md release claims and gate them against reality (#1163)
- Add OSSF Scorecard workflow and README badge (#1164)
- Cherry-pick safe StepSecurity hardening from #1167 (#1168)
- Complete StepSecurity workflow hardening (SHA-pin all workflows) (#1170)
- Raise OpenSSF Scorecard (token-permissions, signed-releases, branch-protection) (#1172)
- Remove 'github-actions' from Renovate config (#1174)
- Propagate least-privilege permissions to bundle templates (#1178)
- Align branch-protection ruleset with applied state (#1179)
- Fix `book` workflow failure caused by editable install package discovery (#1180)
- Harden branch-protection ruleset and prep Code-Review/CII (#1189)
- Bump version 0.18.9 → 0.18.10

## [0.18.9] - 2026-06-10

### Dependencies
- *(deps)* Lock file maintenance (#1144)

### Maintenance
- Chore(deps)(deps): bump jebel-quant/rhiza in the github-actions group (#1145)

### Other Changes
- Fail fast on native Windows shells and run Windows CI tests under bash (#1146)
- Bump version 0.18.8 → 0.18.9

## [0.18.8] - 2026-06-06

### Other Changes
- Update workflow references to version 0.18.7
- Bump version 0.18.7 → 0.18.8

## [0.18.7] - 2026-06-06

### Bug Fixes
- *(ci)* Install chromium in GitLab CI jobs for kaleido/plotly image export
- *(ci)* Use versioned remote ref for configure-git-auth action (#1143)

### Other Changes
- Bump version 0.18.6 → 0.18.7

## [0.18.6] - 2026-06-04

### Dependencies
- *(deps)* Lock file maintenance (#1140)

### Maintenance
- Chore(deps-dev)(deps-dev): bump plotly in the python-dependencies group (#1142)
- Chore(deps)(deps): bump jebel-quant/rhiza in the github-actions group (#1141)

### Other Changes
- Add optional, toggleable grayskull-based conda recipe generation to release pipeline (#1137)
- Bump version 0.18.5 → 0.18.6

## [0.18.5] - 2026-05-31

### New Features
- *(devcontainer)* Link github-devcontainer overlay via recommends and add bundle combination tests (#1129)
- Add mutation testing via mutmut (#1138)

### Maintenance
- Skip book workflow on forks
- Bump workflow stubs v0.16.0 → v0.18.4 in bundles
- *(tests)* Move rhiza-specific tests to correct locations (#1139)
- Enforce monotonic release tags and align pyproject sync tests (#1133)

### Other Changes
- Delete bundles/core/pyproject.toml.template (#1130)
- Bump version 0.18.4 → 0.18.5

## [0.18.4] - 2026-05-28

### Maintenance
- Move test_lfs.py to lfs bundle, test_gh_aw/github targets to gh-aw bundle
- Move test-pyproject target and test file to tests bundle

### Other Changes
- Bump version 0.18.3 → 0.18.4

## [0.18.3] - 2026-05-28

### Bug Fixes
- Resolve Windows CI failures and reduce LFS skip noise
- Comment out optional_dirs check in test_root_contains_expected_directories
- Sync bundle copy of test_project_layout.py with root .rhiza/

### Maintenance
- Add lint dependency group check to test-pyproject
- Move rhiza-only tests from .rhiza/tests/ to tests/
- Delete test_lfs_structure.py, fold existence checks into integration
- Delete test_completions.py and test_config_files.py from structure/

### Other Changes
- Bump version 0.18.2 → 0.18.3

## [0.18.2] - 2026-05-28

### New Features
- Group bundles by platform in explain-bundles output

### Maintenance
- Align core bundle doctor.mk with .rhiza version
- Sync ty version constraint in core bundle with .rhiza
- Add bundle-root sync check and fix all stale bundle files

### Other Changes
- Bump version 0.18.1 → 0.18.2

## [0.18.1] - 2026-05-28

### Maintenance
- Rename pyproject.toml to .template and centralize test fixtures (#1125)

### Other Changes
- Bump version 0.18.0 → 0.18.1

## [0.18.0] - 2026-05-28

### New Features
- *(ci)* Add lowest-deps job to rhiza_ci workflow
- *(ci)* Run typecheck job across full Python version matrix
- Add make explain-bundles onboarding target

### Bug Fixes
- Quote pre-commit entry to fix YAML syntax error in no-rej-files hook
- Bump pyyaml lower bound to 6.0.1 to fix lowest-deps build failure
- *(ci)* Install .rhiza/requirements in lowest-deps job
- *(ci)* Run uv sync before pip install in lowest-deps job
- *(ci)* Pass GITLEAKS_LICENSE through reusable CI workflow (#1106)

### Documentation
- Add comprehensive repository quality analysis
- Document GNU Make requirement and add BSD make guard
- Add bundle dependency map to glossary (#1085)
- Add worked “new bundle” tutorial to EXTENDING_RHIZA (#1102)
- Revisit README and document downstream expectations (#1124)

### Dependencies
- *(deps)* Introduce uv lint/test/docs groups for lightweight installs (#1117)

### Maintenance
- Enforce required Renovate manager coverage in validation test
- Add end-to-end downstream sync test for minimal git repo (#1087)
- Add pytest-xdist to test requirements
- *(bundles)* Add bundle×platform compatibility matrix (144 parametrized cases) (#1103)
- Add global pytest timeout and sync failure-mode coverage (#1119)
- Remove stale Claude agent worktree references

### Other Changes
- Revert "docs: add comprehensive repository quality analysis"
- Add scoped shellcheck pre-commit hook for `.rhiza/utils` scripts (#1084)
- Formalize bundle dependency DAG validation (#1101)
- Add GitHub/GitLab CI parity smoke test (#1099)
- [WIP] Document global-patch propagation pattern for cross-bundle changes (#1100)
- [WIP] Add CI step to automate Bandit suppression review and simplify suppression audit (#1104)
- Revert "fix(ci): pass GITLEAKS_LICENSE through reusable CI workflow (#1106)"
- Parallelize `make test` and bound Marimo notebook runtime (#1107)
- Add `make doctor` diagnostics and bundle-sync troubleshooting guide (#1114)
- Add bundle invariant test for duplicate file inclusion (#1121)
- Enforce per-job time budgets and standardize cache keys (#1118)
- Add docs build cache/timing and benchmark baseline workflow (#1123)
- Add core pyproject template and enforce minimum pyproject structure in downstream validation (#1122)
- Bump version 0.17.0 → 0.18.0

## [0.17.0] - 2026-05-27

### Documentation
- *(github)* Explain why rhiza_release cannot use a workflow stub

### Other Changes
- Bump version 0.16.0 → 0.17.0

## [0.16.0] - 2026-05-27

### New Features
- Add workflow_call support to rhiza_release workflow
- Add workflow_call support to weekly and gh-aw-validate workflows

### Bug Fixes
- *(book)* Run docs server via uv in `serve` target (#1074)

### Maintenance
- Add CodeFactor config to exclude bundles/ from analysis
- Add .codefactor.yml to core bundle
- Remove .codefactor.yml from core bundle
- Bump workflow stubs to rhiza v0.16.0

### Other Changes
- Bump version 0.15.3 → 0.16.0

## [0.15.3] - 2026-05-26

### Bug Fixes
- Pin configure-git-auth action to v0.15.2 instead of @main
- Downgrade setup-uv from v8.1.0 to v7.6.0

### Other Changes
- Bump version 0.15.2 → 0.15.3

## [0.15.2] - 2026-05-26

### Bug Fixes
- Strip whitespace from PYTHON_VERSION read from .python-version

### Other Changes
- Bump version 0.15.1 → 0.15.2

## [0.15.1] - 2026-05-26

### Bug Fixes
- Skip test_bundles_directory_exists in downstream repos
- Correct release workflow trigger assertions in test_workflow_stubs

### Maintenance
- Register kaleido pytest mark in pytest.ini
- Add 75 new tests across bundle content, combinations, and sync

### Other Changes
- Bump version 0.15.0 → 0.16.1
- Bump version 0.15.0 → 0.15.1

## [0.15.0] - 2026-05-26

### New Features
- Overhaul bundle structure, testing, and GitHub workflows (#1072)

### Other Changes
- Bump version 0.14.0 → 0.15.0

## [0.14.0] - 2026-05-25

### New Features
- Introduce bundle-centric directory layout (#1071)

### Other Changes
- Bump version 0.13.3 → 0.14.0

## [0.13.3] - 2026-05-25

### Bug Fixes
- Use absolute action reference for configure-git-auth
- Use absolute action reference for configure-git-auth
- Use absolute action reference for configure-git-auth
- Remove tests asserting unexpanded reusable workflow jobs (#1070)

### Other Changes
- Remove .github/actions from template bundles
- Bump version 0.13.2 → 0.13.3

## [0.13.2] - 2026-05-25

### New Features
- Add workflow_call support and github-specific workflow bundles

### Other Changes
- Delete .github/workflows/rhiza_quality.yml (#1069)
- Bump version 0.13.1 → 0.13.2

## [0.13.1] - 2026-05-25

### Bug Fixes
- Add github as dependency of github-book, github-marimo, github-tests

### Maintenance
- Add bundle reliability tests and fix book.mk ownership conflict (#1068)

### Other Changes
- Bump version 0.13.0 → 0.13.1

## [0.13.0] - 2026-05-25

### New Features
- Add workflow stubs and granular gitlab/github bundles

### Bug Fixes
- Handle {source, dest} dict entries in template bundle tests

### Maintenance
- Bump .rhiza-version to 0.15.0 (#1067)

### Other Changes
- Bump version 0.12.0 → 0.13.0

## [0.12.0] - 2026-05-24

### New Features
- Remove .github/workflows from template bundles

### Other Changes
- Bump version 0.11.0 → 0.12.0

## [0.11.3] - 2026-05-24

### New Features
- Add workflow_call trigger to support reusable workflow usage
- Add workflow_call trigger with direct/create-pr inputs

## [0.11.2] - 2026-05-24

### New Features
- Add workflow_call trigger to support reusable workflow usage
- Add workflow_call trigger to support reusable workflow usage

## [0.11.1] - 2026-05-24

### New Features
- Add workflow_call trigger to support reusable workflow usage

### Bug Fixes
- Remove tests for generate-matrix/test jobs no longer in ci workflow

## [0.11.0] - 2026-05-24

### New Features
- Add RHIZA_SYNC_SCHEDULE variable to override default sync cron (#955)

### Dependencies
- *(deps)* Update github/codeql-action action to v4.36.0 (#1063)
- *(deps)* Update docker/setup-buildx-action action to v4.1.0 (#1062)
- *(deps)* Update docker/login-action action to v4.2.0 (#1061)

### Other Changes
- Update template-bundles and bump version 0.12.1 → 0.14.1
- Bump version 0.10.9 → 0.11.0

## [0.10.9] - 2026-05-22

### Other Changes
- Fix missing uv install in update-changelog CI job
- Bump version 0.10.8 → 0.10.9

## [0.10.8] - 2026-05-22

### New Features
- Update CHANGELOG.md on every release via git-cliff (#1052)

### Bug Fixes
- *(docker)* Upgrade pip to 26.1 to fix CVE-2026-6357 (#1058)

### Dependencies
- *(deps)* Lock file maintenance (#1049)
- *(deps)* Update dependency astral-sh/uv to v0.11.16 (#1053)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.15.14 (#1054)
- *(deps)* Update pre-commit hook jebel-quant/rhiza-hooks to v0.4.0 (#1056)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.11.16 (#1055)
- *(deps)* Update ghcr.io/devcontainers/features/docker-in-docker docker tag to v3 (#1057)

### Maintenance
- Chore(deps-dev)(deps-dev): bump numpy in the python-dependencies group (#1050)
- Generate CHANGELOG.md with git-cliff

### Other Changes
- Fix flaky CI uv setup by retrying failed install once (#1060)
- Bump version 0.10.7 → 0.10.8

## [0.10.7] - 2026-05-17

### New Features
- *(ci)* Parameterize CI OS matrix via RHIZA_CI_OS_MATRIX (#1040)

### Dependencies
- *(deps)* Update dependency astral-sh/uv to v0.11.11 (#1036)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.11.11 (#1037)
- *(deps)* Update github/codeql-action action to v4.35.4 (#1039)
- *(deps)* Update dependency astral-sh/uv to v0.11.12 (#1041)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.11.12 (#1042)
- *(deps)* Lock file maintenance (#1043)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.15.13 (#1047)
- *(deps)* Update dependency astral-sh/uv to v0.11.14 (#1045)
- *(deps)* Update github/codeql-action action to v4.35.5 (#1046)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.11.14 (#1048)

### Maintenance
- Chore(deps-dev)(deps-dev): bump the python-dependencies group with 2 updates (#1044)

### Other Changes
- Remove 'make coverage-badge'
- Bump version 0.10.6 → 0.10.7

## [0.10.6] - 2026-05-06

### New Features
- Introduce layered bundle/profile model with local-first bundles (#1028)

### Bug Fixes
- *(tests)* Skip GitHub-specific security checks when github bundle not included (#1027)

### Dependencies
- *(deps)* Lock file maintenance (#1029)
- *(deps)* Update github/codeql-action action to v4.35.3 (#1032)
- *(deps)* Update dependency astral-sh/uv to v0.11.10 (#1031)
- *(deps)* Update pre-commit hook python-jsonschema/check-jsonschema to v0.37.2 (#1034)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.11.10 (#1033)

### Maintenance
- Chore(deps-dev)(deps-dev): bump marimo in the python-dependencies group (#1030)
- Restore renovate.json

### Other Changes
- Delete renovate.json
- Bump version 0.10.5 → 0.10.6

## [0.10.5] - 2026-04-29

### New Features
- *(ci)* Add coverage regex to ci:test job
- Add no-python-cache-files local pre-commit hook (#1026)

### Dependencies
- *(deps)* Update dependency astral-sh/uv to v0.11.8 (#1021)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.11.8 (#1023)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.15.12 (#1022)
- *(deps)* Update aquasecurity/trivy-action action to v0.36.0 (#1024)
- *(deps)* Update ghcr.io/devcontainers/features/node docker tag to v2 (#1025)

### Other Changes
- Bump version 0.10.4 → 0.10.5

## [0.10.4] - 2026-04-27

### New Features
- Move semgrep.yml from .github to .rhiza (#1020)

### Bug Fixes
- Ensure _book output dir exists before touching .nojekyll
- *(book)* Pin zensical>=0.0.36 to avoid stale CI cache resolving broken older version

### Dependencies
- *(deps)* Lock file maintenance (#1018)

### Other Changes
- Bump python-dotenv to version 1.2.2 (#1017)
- Bump version 0.10.3 → 0.10.4

## [0.10.3] - 2026-04-25

### New Features
- *(core)* Add .rhiza/utils to core bundle

### Bug Fixes
- *(security)* Warn on tooling CVEs, fail only on runtime dep vulnerabilities (#1016)

### Other Changes
- Remove link-check job from rhiza_quality.yml (for gitlab)
- Remove weekly link-check job from CI pipeline (for gitlab)
- Remove tree command from book.mk
- Bump version 0.10.2 → 0.10.3

## [0.10.2] - 2026-04-22

### Bug Fixes
- *(ci)* Use git lfs install --force to avoid hook conflict on runners
- *(ci)* Use git lfs install --force to avoid hook conflict on runners

### Dependencies
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.15.11 (#1012)
- *(deps)* Update astral-sh/setup-uv action to v8.1.0 (#1013)
- *(deps)* Lock file maintenance (#1014)

### Maintenance
- Replace removed workflows with current rhiza equivalents
- Chore(deps-dev)(deps-dev): bump marimo in the python-dependencies group (#1015)

### Other Changes
- Move semgrep.yml to test bundle section
- Update mkdocs
- Bump version 0.10.1 → 0.10.2

## [0.10.1] - 2026-04-18

### Other Changes
- Remove .rhiza/docs from template bundles
- Remove mkdocs and related dependencies
- Remove custom targets comment from Makefile
- Update MKDOCS_EXTRA_PACKAGES in Makefile
- Remove README.md from template bundles
- Skip gh-aw and github target tests when their .mk files are missing
- Adr revisited
- Adr revisited
- No longer mkdocs
- Move coverage badge into book build; drop gh-pages branch usage
- Remove rhiza_benchmarks.yml and gh-pages benchmark storage
- Fix coverage-badge test assertion to match genbadge[coverage] invocation
- Change Standalone status for GitHub and GitLab bundles
- Accept 504 Gateway Timeout in lychee link checker
- Cleaner github vs gh-aw
- Remove duplicate .rhiza/semgrep.yml (canonical copy is .github/semgrep.yml)
- Bump version 0.10.0 → 0.10.1

## [0.10.0] - 2026-04-17

### New Features
- Add .bandit INI file as single source of truth for bandit configuration (#997)

### Bug Fixes
- Fix nav report paths to match _tests folder names
- Fix README rendering in MkDocs and remove persistent nav sections

### Documentation
- Fix template documentation issues from Copilot review (#999)

### Dependencies
- *(deps)* Update pre-commit hook jebel-quant/rhiza-hooks to v0.3.3 (#995)
- *(deps)* Update dependency astral-sh/uv to v0.11.7 (#1000)
- *(deps)* Update github/codeql-action action to v4.35.2 (#1001)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.11.7 (#1002)

### Maintenance
- Add tests for rhiza_weekly.yml jobs and Makefile targets (#994)
- Move `adr` target from root Makefile to `.rhiza/make.d/gh-aw.mk` (#1011)

### Other Changes
- Interrogate
- Remove pdoc from documentation dependencies
- Replace `uvx uv run` with `uv run --script` in marimo workflow (#1004)
- Change default AI model to claude-sonnet-4.6 (#1005)
- Add mike dependency to documentation requirements (#1006)
- Add versioning configuration to mkdocs (#1007)
- Add zensical>=0.0.33 to docs requirements
- Remove mkdocs-build, mkdocs-serve, and mkdocs targets from book.mk
- Update tests to reflect removal of mkdocs-build, mkdocs-serve, mkdocs targets
- Add ROOT variable to book.mk via git rev-parse --show-toplevel
- Add serve target to book.mk using Python's built-in HTTP server
- Simplify book.mk: replace _MKDOCS_CFG with inline \${ROOT}/mkdocs.yml
- Remove nav section from mkdocs-base.yml
- No need for notebooks.md
- No need for notebooks.md
- No need for notebooks.md
- No need for report.md
- Simplify _book-reports to copy _tests directly into docs/reports
- Add theme name: material to fix CI build
- Clean up mkdocs.yml by removing duplicates
- Replace lucide toggle icons with material icons for CI compatibility
- Update mkdocs.yml
- Switch book build to use zensical build command
- Bump version 0.9.5 → 0.10.0

## [0.9.5] - 2026-04-13

### Other Changes
- Add CI job to catch unresolved .rej patch files
- Extend conflict check to also catch merge conflict markers
- Delete .github/ISSUE_TEMPLATE/config.yml
- Don't copy over excessive documentation from rhiza
- Bump version 0.9.4 → 0.9.5

## [0.9.4] - 2026-04-13

### Bug Fixes
- Fixing a missing book makefile

### Other Changes
- Index fed by README
- Bump version 0.9.3 → 0.9.4

## [0.9.3] - 2026-04-13

### New Features
- *(core)* Add important docs files and folders to core bundle (#991)

### Dependencies
- *(deps)* Lock file maintenance (#985)

### Other Changes
- Enhance book build process with mkdocs config detection
- Delete docs/SECURITY.md
- Remove docs/SECURITY.md from template-bundles.yml
- Add docs/mkdocs-base.yml base config with INHERIT (#986)
- Revise Rhiza documentation to remove old content (#987)
- Reorganise docs/ into subdirectories by topic (#988)
- Docs (#989)
- Bump version 0.9.2 → 0.9.3

## [0.9.2] - 2026-04-12

### Dependencies
- *(deps)* Update actions/upload-artifact action to v7.0.1 (#977)
- *(deps)* Update actions/upload-pages-artifact action to v5 (#982)
- *(deps)* Update astral-sh/setup-uv action to v8 (#983)
- *(deps)* Update peter-evans/create-pull-request action to v8.1.1 (#979)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.11.6 (#981)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.15.10 (#980)
- *(deps)* Update dependency astral-sh/uv to v0.11.6 (#978)

### Other Changes
- Copilot/add GitHub and gitlab validation (#984)
- Bump version 0.9.1 → 0.9.2

## [0.9.1] - 2026-04-12

### New Features
- *(docs.mk)* Add MKDOCS_EXTRA_PACKAGES to extend uvx package list without editing template (#975)
- *(gitlab)* Bring GitLab rhiza_validate to parity with GitHub Actions equivalent (#952)

### Bug Fixes
- *(book)* Use MARIMO_FOLDER in _book-notebooks, fix double-nested links, narrow .gitignore (#973)

### Dependencies
- *(deps)* Lock file maintenance (#971)

### Other Changes
- Remove security and quality scan targets
- Delete book/marimo/notebooks directory (#976)
- Bump version 0.9.0 → 0.9.1

## [0.9.0] - 2026-04-03

### Dependencies
- *(deps)* Update dependency astral-sh/uv to v0.11.3 (#961)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.15.9 (#962)
- *(deps)* Update pre-commit hook jebel-quant/rhiza-hooks to v0.3.2 (#964)

### Maintenance
- Merge origin/main into main, keep workflow consolidation from release/v0.8.21

### Other Changes
- Update rhiza_sync.yml
- Bump version 0.8.21 → 0.9.0

## [0.8.21] - 2026-04-03

### New Features
- Add suppression-audit makefile target (#896)
- Use git-cliff for release notes in rhiza_release.yml (#901)
- Add lychee link check workflow and fix make security (#906)
- Add `license` make target to quality.mk for license compliance scanning (#914)
- Add rhiza_paper.yml — LaTeX paper compilation workflow (#920)
- Exclude recipe/meta.yaml from check-yaml pre-commit hook (#931)
- Relocate Marimo notebooks to docs/notebooks (#939)
- Add .gitlab/workflows/rhiza_quality.yml as GitLab equivalent of GitHub quality workflow (#950)
- Add `license` make target to quality.mk for license compliance scanning (#914)

### Bug Fixes
- Analyse-repo target uses Claude CLI instead of Copilot CLI (#902)
- Resolve broken file references in README and template bundles
- Update rhiza_paper.yml paths from paper/ to docs/paper/

### Documentation
- Update requirements README to reflect current dependencies
- Clean up README formatting and remove outdated references

### Dependencies
- *(deps)* Update pre-commit hook jebel-quant/rhiza-hooks to v0.3.1 (#891)
- *(deps)* Lock file maintenance (#892)
- *(deps)* Lock file maintenance (#894)
- *(deps)* Update dependency astral-sh/uv to v0.11.2 (#924)
- *(deps)* Update pre-commit hook python-jsonschema/check-jsonschema to v0.37.1 (#923)
- *(deps)* Update actions/deploy-pages action to v5 (#926)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.15.8 (#922)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.11.2 (#925)
- *(deps)* Lock file maintenance (#953)
- *(deps)* Update astral-sh/setup-uv action to v8 (#968)
- *(deps)* Update github/codeql-action action to v4.35.1 (#967)
- *(deps)* Update pre-commit hook rhysd/actionlint to v1.7.12 (#965)
- *(deps)* Update docker/login-action action to v4.1.0 (#966)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.11.3 (#963)

### Maintenance
- Remove branch-based trigger restrictions from rhiza_sync workflow
- Sync .github/agents from tschm/jquantstats
- Consolidate root-level community files into .github/ (#938)
- Consolidate individual rhiza_ CI workflows into rhiza_quality and rhiza_validate (#940)
- Move paper into docs/paper (#945)
- Move presentation/ folder to docs/presentations/ (#948)
- Merge main into release/v0.8.21, keep workflow consolidation

### Other Changes
- Add mkdocs and related dependencies to docs.txt (#916)
- Update uv version and CI configuration for multiple OS (#921)
- Mkdocs2 (#917)
- Delete REPOSITORY_ANALYSIS.md
- Delete .claude directory
- Update ruff.toml to change notebook path pattern (#941)
- Delete .github/README.md
- Move notebooks into docs/notebooks (#943)
- Delete book directory (#946)
- Bump version 0.8.16 → 0.8.17
- Merge remote-tracking branch 'origin/main' into release/v0.8.21
- Update README.md
- Update .github/workflows/rhiza_sync.yml
- Update Makefile
- Merge branch 'main' into release/v0.8.21
- Merge branch 'main' into release/v0.8.21
- Merge branch 'main' into release/v0.8.21
- Bump version 0.8.20 → 0.8.21

## [0.8.20] - 2026-04-02

### Bug Fixes
- Align rhiza_weekly.yml comment with actual triggers
- Add pull_request trigger and fix on: syntax in rhiza_ci.yml

### Documentation
- Fix bibliography formatting and add bibtex to paper build

### Maintenance
- Update semgrep config path to .rhiza/semgrep.yml
- Consolidate GitHub Actions workflows
- Consolidate GitLab CI workflows to mirror GitHub Actions structure

### Other Changes
- Update .github/workflows/rhiza_sync.yml
- Bump version 0.8.19 → 0.8.20

## [0.8.19] - 2026-04-01

### New Features
- Add GitLab CI workflows for link checking and paper compilation

### Bug Fixes
- Update broken markdown links to correct file paths

### Maintenance
- Update template-bundles.yml to replace deprecated workflows with `rhiza_quality.yml`
- Simplify CI trigger by removing branch restrictions
- Remove branch restrictions from GitHub Actions triggers
- Remove `--exclude-mail` flag from link checker configuration
- Remove branch restrictions from `rhiza_validate.yml` trigger
- Update `.rhiza/template-bundles.yml` to replace outdated workflow references with `.rhiza/semgrep.yml`
- Remove `rhiza_pip_audit.yml` from template-bundles.yml
- Remove `rhiza_security.yml` from template-bundles.yml
- Remove event-based restrictions from `rhiza_validate.yml` triggers
- Consolidate `license` and `semgrep` checks into `rhiza_validate.yml` and remove standalone workflows

### Other Changes
- Paper.mk
- Bump version 0.8.18 → 0.8.19

## [0.8.18] - 2026-04-01

### New Features
- Add paper, presentations, and devcontainer docs from main

### Maintenance
- Move .semgrep.yml to .rhiza/semgrep.yml
- Delete REPOSITORY_ANALYSIS.md
- Consolidate CI workflows from main
- Sync .pre-commit-config.yaml and GitLab CI from origin/main
- Remove deprecated `.claude/plan.md` and `.claude/quality.md` files
- Sync .gitlab/README.md from origin/main

### Other Changes
- Bump version 0.8.17 → 0.8.18

## [0.8.17] - 2026-03-31

### New Features
- Exclude recipe/meta.yaml from check-yaml pre-commit hook (#931)
- Add lychee link check workflow and fix make security (#906)
- Add `license` make target to quality.mk for license compliance scanning (#914)

### Dependencies
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.15.8 (#922)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.11.2 (#925)
- *(deps)* Update actions/deploy-pages action to v5 (#926)
- *(deps)* Update pre-commit hook python-jsonschema/check-jsonschema to v0.37.1 (#923)
- *(deps)* Update dependency astral-sh/uv to v0.11.2 (#924)

### Other Changes
- Update uv version and CI configuration for multiple OS (#921)
- Bump version 0.8.16 → 0.8.17

## [0.8.16] - 2026-03-22

### New Features
- Add rhiza_typecheck workflow with ty integration (#881)
- Add license compliance scan (make license + rhiza_license workflow) (#887)
- Add Semgrep static analysis (make semgrep + rhiza_semgrep workflow) (#888)
- Add issue templates to github template bundle (#890)

### Bug Fixes
- Use `make validate` in CI so `post-validate` hooks fire (#884)

### Other Changes
- Remove serial notebook testing from .rhiza/tests (#879)
- Update .gitignore to exclude output directory (#882)
- Feat/license compliance (#889)
- Update discussion URL in issue template config
- Bump version 0.8.15 → 0.8.16

## [0.8.15] - 2026-03-21

### Dependencies
- *(deps)* Update github/codeql-action action to v4.34.1 (#877)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.10.12 (#876)
- *(deps)* Update dependency astral-sh/uv to v0.10.12 (#874)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.15.7 (#875)

### Other Changes
- Remove page link cards from minibook template (#872)
- Claude/remove doc links lg f ct (#873)
- Bump version 0.8.14 → 0.8.15

## [0.8.14] - 2026-03-19

### New Features
- Add coverage badge generation via gh-pages (#863)
- Add XML coverage report output to test target (#871)

### Bug Fixes
- *(ci)* Align artifact versions and guard badge steps on missing coverage
- *(ci)* Revert upload-artifact to v7 (v8 does not exist)

### Maintenance
- Chore(deps-dev)(deps-dev): bump marimo in the python-dependencies group (#860)
- Replace deptry container with setup-uv action and update Makefile comments
- *(ci)* Replace container image with setup-uv action in security workflow

### Other Changes
- Skip coverage-badge if there is no src folder (#865)
- Bump version 0.8.13 → 0.8.14

## [0.8.13] - 2026-03-17

### New Features
- Make book bundle standalone (#853)
- Extract benchmarks into its own bundle depending on tests (#855)
- Make marimo bundle depend on book bundle (#857)
- Re-add deprecated `materialize` target pointing to `sync` (#859)

### Dependencies
- *(deps)* Update dependency astral-sh/uv to v0.10.10 (#844)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.10.10 (#845)
- *(deps)* Lock file maintenance (#846)
- *(deps)* Update ncipollo/release-action action to v1.21.0 (#847)
- *(deps)* Update dependency astral-sh/uv to v0.10.11 (#848)
- *(deps)* Update astral-sh/setup-uv action to v7.6.0 (#850)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.10.11 (#849)
- *(deps)* Update github/codeql-action action to v4.33.0 (#851)

### Other Changes
- Bump version 0.8.12 → 0.8.13

## [0.8.12] - 2026-03-13

### New Features
- Add GitLab CI Marimo notebooks workflow (#843)

### Other Changes
- Update UV image version 0.9.18 → 0.9.30 in marimo job template
- Bump version 0.8.11 → 0.8.12

## [0.8.11] - 2026-03-13

### Bug Fixes
- Correct typos in .gitlab/workflows/rhiza_release.yml (#842)
- Resolve release workflow deprecation warnings (#840)

### Other Changes
- Bump version 0.8.10 → 0.8.11

## [0.8.10] - 2026-03-13

### Dependencies
- *(deps)* Update astral-sh/setup-uv action to v7.4.0 (#833)
- *(deps)* Update actions/download-artifact action to v8.0.1 (#834)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.15.6 (#835)
- *(deps)* Update astral-sh/setup-uv action to v7.5.0 (#836)

### Other Changes
- Delete book/marimo/notebooks/demo.py (#837)
- Bump version 0.8.9 → 0.8.10

## [0.8.9] - 2026-03-10

### New Features
- Add per-notebook artefact folders for rhiza_marimo runs (#832)

### Bug Fixes
- Remove module docstring from rhiza.py so marimo recognises it as a notebook

### Maintenance
- Chore(deps-dev)(deps-dev): bump numpy in the python-dependencies group (#830)

### Other Changes
- Bump version 0.8.8 → 0.8.9

## [0.8.8] - 2026-03-10

### Dependencies
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.10.9 (#828)
- *(deps)* Update dependency astral-sh/uv to v0.10.9 (#827)
- *(deps)* Update aquasecurity/trivy-action action to v0.35.0 (#829)

### Other Changes
- Remove emojis from session hooks, use text error codes (#826)
- Analysis
- Bump version 0.8.7 → 0.8.8

## [0.8.7] - 2026-03-09

### Dependencies
- *(deps)* Lock file maintenance (#823)

### Maintenance
- Update rhiza.mk to use equality for version sync (#824)

### Other Changes
- Rename workflow from 'Renovate Rhiza Template Sync' to 'Rhiza Template Sync'
- Update Rhiza version from 0.11.6 to 0.12.1
- Bump version 0.8.6 → 0.8.7

## [0.8.6] - 2026-03-06

### Dependencies
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.10.7 (#811)
- *(deps)* Update astral-sh/setup-uv action to v7.3.1 (#810)
- *(deps)* Lock file maintenance (#812)
- *(deps)* Update dependency astral-sh/uv to v0.10.8 (#815)
- *(deps)* Update docker/setup-buildx-action action to v4 (#821)
- *(deps)* Update pre-commit hook igorshubovych/markdownlint-cli to v0.48.0 (#819)
- *(deps)* Update github/codeql-action action to v4.32.6 (#816)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.10.8 (#818)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.15.5 (#817)
- *(deps)* Update docker/login-action action to v4 (#820)

### Maintenance
- Chore(deps)(deps): bump aquasecurity/trivy-action (#814)
- Chore(deps-dev)(deps-dev): bump plotly in the python-dependencies group (#813)

### Other Changes
- Bump version to 0.11.6 (#809)
- Revisit bundles (#822)
- Nvm update
- Failed bump/release
- Bump version 0.8.5 → 0.8.6

## [0.8.5] - 2026-02-27

### Dependencies
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.15.4 (#802)
- *(deps)* Update actions/upload-artifact action to v4.6.2 (#800)
- *(deps)* Update pre-commit hook pycqa/bandit to v1.9.4 (#804)
- *(deps)* Update actions/attest-build-provenance action to v4 (#806)
- *(deps)* Update actions/attest-sbom action to v4 (#807)
- *(deps)* Update github artifact actions (#808)
- *(deps)* Update pre-commit hook python-jsonschema/check-jsonschema to v0.37.0 (#805)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.10.6 (#803)
- *(deps)* Update dependency astral-sh/uv to v0.10.7 (#801)

### Other Changes
- Bump version 0.8.4 → 0.8.5

## [0.8.4] - 2026-02-27

### New Features
- Upload book as downloadable workflow artifact (#793)

### Bug Fixes
- Replace `uvx hatch build` with `uv build` in release workflows (#798)

### Other Changes
- Remove 'Synced with Rhiza' badge (#796)
- Replace `uvx rhiza materialize` with `uvx rhiza sync` (#795)
- Update Rhiza version from 0.11.2 to 0.11.5 (#799)
- Bump version 0.8.3 → 0.8.4

## [0.8.3] - 2026-02-24

### Bug Fixes
- Document subprocess security exceptions in test conftest files
- Handle pytest exit code 5 in hypothesis-test target

### Maintenance
- Move all type checking to ty (#786)
- Remove version field from template-bundles.yml (#788)
- Chore(deps)(deps): bump aquasecurity/trivy-action (#789)

### Other Changes
- Missing gh-aw.mk in template-bundle
- Update Rhiza version from 0.11.0 to 0.11.2
- Add _site to .gitignore (#791)
- Bump version 0.8.2 → 0.8.3

## [0.8.2] - 2026-02-23

### New Features
- Include hypothesis-test HTML report in book (#759)
- Add CodeFactor link to minibook with dynamic repo detection (#777)
- Enable blank issue creation (#779)

### Bug Fixes
- Normalize tag version for version mismatch check (#729)
- Pin mkdocs<2.0 and mkdocs-material<10.0 to avoid MkDocs 2.0 incompatibility (#743)
- Add benchmark dependency to book target so Benchmarks panel is built
- Enable Mermaid diagram rendering in MkDocs documentation (#747)
- Include logo inside docs_dir so MkDocs copies it to the build
- Set hypothesis report title to "Hypothesis tests"
- Set hypothesis HTML report title via conftest hook
- Add security exception docs to stress and property conftest files

### Documentation
- Reference rhiza-education in README, ROADMAP, and docs (#755)
- Add issue/PR templates and commit conventions
- Clarify the boundary between rhiza (template) and rhiza-tools (CLI) (#761)
- Fix rhiza-tools → rhiza-cli naming in README and GLOSSARY (#766)
- *(adr)* Backfill ADR-0002 through ADR-0009 (#769)
- Add ADR dropdown menu to mkdocs navigation (#771)
- Clarify tests/ as downstream blueprints, not Rhiza's own test suite (#774)
- Flesh out index.md and restructure mkdocs nav with dropdown sections (#776)
- Update ROADMAP.md to reflect v0.8.1-rc.2 and completed work (#781)

### Dependencies
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.10.4 (#732)
- *(deps)* Update dependency astral-sh/uv to v0.10.4 (#731)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.15.2 (#739)
- *(deps)* Update github/codeql-action action to v4.32.4 (#738)
- *(deps)* Lock file maintenance (#784)

### Maintenance
- Simplify pytest HTML title hooks across test suites

### Other Changes
- Configure Renovate to auto-rebase when behind base branch (#728)
- Add sync-experimental target to rhiza.mk (#730)
- Remove dry-run mode from shell scripts (#700)
- Fix SBOM missing primary component for NTIA compliance (#734)
- Include benchmark results in the compiled book (#741)
- Add `+RHIZA_SKIP` flag to exclude individual README code blocks from readme tests (#745)
- Add official Rhiza logo to MkDocs documentation site (#749)
- Surface template bundles as the primary abstraction for template selection (#753)
- Add stress test suite with make target and book integration (#676)
- Add `coverage-badge` make target to `test.mk` (#737)
- Add SECURITY.md, secret scanning config, and update template bundles (#757)
- Add Architecture Decision Record (ADR) system with AI-powered automation (#212)
- Remove .rhiza/scripts and all references (#751)
- Update bumpversion configuration for template bundles (#762)
- Add no-op docs targets to book.mk for build resilience (#764)
- Fix formatting of version in template-bundles.yml (#767)
- Delete REPOSITORY_ANALYSIS.md (#772)
- Bump version 0.8.1-rc.2 → 0.8.2

## [0.8.1-rc.2] - 2026-02-17

### Dependencies
- *(deps)* Lock file maintenance (#703)
- *(deps)* Update dependency astral-sh/uv to v0.10.3 (#720)
- *(deps)* Update pre-commit hook python-jsonschema/check-jsonschema to v0.36.2 (#722)
- *(deps)* Update actions/checkout action to v6 (#723)
- *(deps)* Update actions/download-artifact action to v7 (#724)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.10.3 (#721)

### Other Changes
- Renovate should be a bundle (#704)
- Security tests (#692)
- Complete GH_AW_INTEGRATION.md audit trail with Phase 6 commit reference (#711) (#712)
- Add maintainability infrastructure: roadmap, debt tracking, and changelog automation (#698)
- Add stress test suite for Rhiza's Makefile and Git operations (#680)
- Update .claude docs to reflect perfect 10/10 quality score achievement
- Update Phase 1 Quick Wins status in .claude/plan.md
- Add renovate_rhiza_sync.yml to template bundles configuration (#725)
- Bump version 0.8.1-rc.1 → 0.8.1-rc.2

## [0.8.0] - 2026-02-15

### Dependencies
- *(deps)* Update pre-commit hook rhysd/actionlint to v1.7.11 (#674)

### Maintenance
- Update Renovate schedule to run nightly (#683)

### Other Changes
- Add copilot-setup-steps.yml and hooks to template-bundles (#664)
- Update pre-commit config to include unsafe arg (#665)
- Display venv activation instructions after make install (#667)
- Make invocations clearer (#668)
- Ignore mypy_cache (#669)
- Improve release flow, introduce publish fasttrack (#672)
- Enable security and simplicity linting, refactor per-file exceptions (#678)
- Enable tagging in .cfg.toml configuration
- Update quality assessments to reflect recent improvements
- Revise shell scripts assessment after verification
- Remove shell script comment weakness from Documentation section
- Fix Renovate schedule syntax validation error (#688)
- Document dependency version rationale (#687)
- Replace mypy with ty type checker (#671)
- Document VSCode extensions configured in devcontainer (#690)
- Fix score mismatches between summary and detailed sections (#684)
- Add architecture documentation: Mermaid diagrams, naming conventions, and quick reference index (#694)
- Update .claude documentation to reflect recent improvements
- Add developer onboarding (#696)
- Update .claude documentation for Developer Experience improvements
- Releasing
- Hotfix release (#701)
- Fix-bump (#702)
- Bump version 0.7.5 → 0.8.0

## [0.7.5] - 2026-02-14

### Other Changes
- Update renovate.json
- Add workflow to sync rhiza template files (#662)
- Fix formatting in renovate.json (#663)
- Bump version 0.7.4 → 0.7.5

## [0.7.4] - 2026-02-14

### Other Changes
- Enable automatic version tracking for template.yml via Renovate (#658)
- Add test to validate template-bundles.yml file references (#601)
- Bump version 0.7.3 → 0.7.4

## [0.7.3] - 2026-02-14

### Other Changes
- Cyclonedx bom (#661)
- Bump version 0.7.2 → 0.7.3

## [0.7.2] - 2026-02-14

### Documentation
- Consolidate infrastructure docs into .rhiza/docs/ (#638)

### Dependencies
- *(deps)* Update pre-commit hook jebel-quant/rhiza-hooks to v0.2.1 (#606)
- *(deps)* Update dependency astral-sh/uv to v0.10.1 (#607)
- *(deps)* Lock file maintenance (#608)
- *(deps)* Update dependency astral-sh/uv to v0.10.2 (#620)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.10.2 (#621)
- *(deps)* Update actions/cache action to v5 (#625)
- *(deps)* Update dependency astral-sh/uv to v0.10.2 (#624)
- *(deps)* Update actions/upload-artifact action to v4.6.2 (#648)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.15.1 (#649)
- *(deps)* Update aquasecurity/trivy-action action to v0.34.0 (#650)
- *(deps)* Update actions/attest-sbom action to v3 (#651)
- *(deps)* Update github/codeql-action action (#653)
- *(deps)* Lock file maintenance (#654)
- *(deps)* Update github artifact actions (major) (#652)

### Maintenance
- Move user customizations from .rhiza/make.d to root Makefile (#589)
- Make tests more DRY (#610)

### Other Changes
- Sync template-bundles.yml version to 0.7.1
- Remove unsupported CLAUDE_INSTALL_DIR environment variable (#587)
- Bundle rhiza tests into rhiza workflows (#590)
- Remove local version_matrix.py - migrate to rhiza-tools (#594)
- Add LFS template bundle with comprehensive test suite (#574)
- Keep a testing placeholder (#595)
- We should not break for no test folder (#597)
- Refactor make.d file references in template-bundles.yml (#598)
- Add missing mk links to template bundles (#602)
- Skip LFS tests when lfs.mk is not present (#604)
- Migrate benchmarks (#588)
- Make lfs tests less rigid (#609)
- Modify bandit command to include config file (#605)
- Delete docs/BENCHMARK.md (#614)
- Create .gitkeep (#615)
- Cache pre-commit environments in CI (#622)
- Add LFS support to GitHub Actions workflow (#619)
- Fix bump target to locate pre-commit when venv not activated (#623)
- Add technical analysis and quality scoring documents (#375)
- Add SBOM generation to release workflow (#628)
- Add Trivy vulnerability scanning to Docker production workflow (#630)
- Add property-based and load/stress testing infrastructure (#632)
- Fix pip security vulnerability CVE-2025-8869 in Docker image
- Consolidate consecutive RUN instructions in Dockerfile
- Upgrade pip to 26.0 to fix CVE-2026-1703
- Replace rhiza-specific benchmarks with placeholder examples (#642)
- Suppress uv environment path mismatch warnings (#645)
- Add `make all` target for local CI validation (#647)
- Add Copilot agent setup steps and session hooks (#643)
- Set default AI model to claude-sonnet-4.5 (#659)
- Update rhiza-hooks to version 0.3.0 (#660)
- Update rhiza to version 0.11.0
- Bump version 0.7.1 → 0.7.2

## [0.7.1] - 2026-02-07

### Dependencies
- *(deps)* Update dependency astral-sh/uv to v0.10.0 (#556)
- *(deps)* Update github/codeql-action action to v4.32.2 (#554)
- *(deps)* Update astral-sh/setup-uv action to v7.3.0 (#555)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.10.0 (#557)
- *(deps)* Lock file maintenance (#581)

### Maintenance
- Migrate and reorganize test suite to .rhiza/tests with categorical structure (#542)
- Add `.rhiza/template-bundles.yml` to define reusable template … (#545)

### Other Changes
- Update .pre-commit-config.yaml (#536)
- Move PRESENTATION and SECURITY (#538)
- Add missing newline to `.rhiza/requirements/tools.txt`
- Revisit tests (#535)
- Cosmetics in pre-commit-config file
- Yaml (#544)
- Add legal and community files section to template (#546)
- Include DevContainer configuration in template-bundles.yml (#547)
- Add benchmarks and Docker sections to template-bundles (#548)
- Update template-bundles.yml (#549)
- Add GitLab CI/CD configuration to template bundles (#550)
- Add `tests` and `marimo` sections to `template-bundles.yml` (#551) (#551)
- Add version field to template-bundles.yml with auto-sync on bump (#553)
- [WIP] Add language identifier to fenced code block in documentation (#559)
- Update CUSTOMIZATION.md with configuration variables (#560)
- Fix installation command for private library (#561)
- Clean up commented includes in rhiza.mk (#562)
- Update release workflow file reference in RELEASING.md
- Clean up template-bundles.yml by removing comments (#565)
- Replace tomli with stdlib tomllib (#564)
- Fix ambiguous directory reference in ASSETS.md (#568)
- Fix composite action token handling via environment variable (#570)
- Revise token scopes section in PRIVATE_PACKAGES.md
- Remove comment about uv version in pre-commit config (#572)
- Update README with token usage details (#571)
- Fix misleading comment referencing non-existent 09-mkdocs.mk (#576)
- Add default value for PDOC_TEMPLATE_DIR (#578)
- Correct test_root_contains_expected_directories structure validation (#580)
- Comment out bumpversion configuration for template-bundles (#584)
- Skip book-related tests when 02-book.mk is missing (#583)
- Remove __init__.py from test directories (#586)
- Bump version 0.7.0 → 0.7.1

## [0.7.0] - 2026-02-05

### Dependencies
- *(deps)* Update dependency astral-sh/uv to v0.9.29 (#508)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.29 (#509)
- *(deps)* Update pre-commit hook abravalheri/validate-pyproject to v0.25 (#511)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.9.29 (#510)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.15.0 (#512)
- *(deps)* Update dependency astral-sh/uv to v0.9.30 (#524)
- *(deps)* Update pre-commit hook astral-sh/uv-pre-commit to v0.9.30 (#526)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.30 (#525)
- *(deps)* Update pre-commit hook jebel-quant/rhiza-hooks to v0.1.4 (#527)

### Other Changes
- Enable private GitHub package dependencies in template workflows (#498)
- Update GitHub workflows to configure git for private repos using GH_P… (#504)
- Fix syntax error in git auth configuration
- Fix bump (#502)
- Configure git auth for private packages (#505)
- Keeping env insync (#503)
- Remove mutmut workflow from test makefile (#506)
- Make GitHub token input optional (#507)
- Update logo path in README.md
- Separate docs target into dedicated docs.mk file (#514)
- Add MkDocs integration to companion book (#523)

## [0.6.2] - 2026-02-02

### Bug Fixes
- Fix make overrides (#417)

### Dependencies
- *(deps)* Update pre-commit hook python-jsonschema/check-jsonschema to v0.36.1 (#425)
- *(deps)* Update dependency astral-sh/uv to v0.9.27 (#423)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.27 (#424)
- *(deps)* Update astral-sh/setup-uv action to v7.2.1 (#460)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.28 (#462)
- *(deps)* Update actions/setup-python action to v6.2.0 (#463)
- *(deps)* Update docker/login-action action to v3.7.0 (#464)
- *(deps)* Update github/codeql-action action to v4.32.0 (#465)
- *(deps)* Update dependency astral-sh/uv to v0.9.28 (#461)
- *(deps)* Update peter-evans/create-pull-request action to v8.1.0 (#466)
- *(deps)* Update python docker tag to v3.14 (#481)
- *(deps)* Update docker docker tag to v29 (#482)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.28 (#480)
- *(deps)* Lock file maintenance (#485)
- *(deps)* Update pre-commit hook jebel-quant/rhiza-hooks to v0.1.3 (#490)
- *(deps)* Update github/codeql-action action to v4.32.1 (#499)

### Other Changes
- Smallfix (#420)
- Ensure rhiza workflows are uppercase (#419)
- Fix test_book.py failures when book folder is absent (#422)
- Pin GitHub Actions to full SemVer versions (#348)
- [WIP] Fix ImportError in test_rhiza_workflows.py (#427)
- Skip SLSA attestation for private repositories (#429)
- Enable Git LFS support in GitHub Actions workflow (#445)
- Fix mypy invocation to use `uv run` instead of `uvx` (#447)
- Delete src directory (#448)
- Docscoverage (#449)
- Add type checking step to Rhiza security workflow (#450)
- Update mypy target dependency in rhiza.mk (#451)
- Update test_docstrings.py (#452)
- Install git-lfs in CI before script (#455)
- Add type checking step to Rhiza security workflow (#457)
- Remove git lfs install from CI workflow (#458)
- Update rhiza_mypy.yml
- Update deptry image version in workflow (#467)
- Update rhiza_validate.yml (#469)
- Update rhiza_deptry.yml (#468)
- Update container image for security scanning workflow (#470)
- Update base image from trixie-slim to bookworm-slim (#471)
- Add gitlab Renovate workflow for automated dependency updates
- Update Docker image version in rhiza_validate.yml (#472)
- Update Docker image version in workflow (#474)
- Update Docker image version in rhiza_sync.yml (#473)
- Update pre-commit image version to 0.9.28 (#475)
- Enable Renovate management for GitLab CI workflows (#477)
- Fix invalid GitLab CI manager name in Renovate config (#479)
- Gitlab (#459)
- Remove devcontainer publishing from GitLab CI/CD (#484)
- Move to rhizahooks (#488)
- Housekeeping (#487)
- Move bandit config to pyproject.toml (#414)
- Refactor doctest discovery to use src_path (#489)
- Tschm docstrings (#492)
- Bump version 0.6.1 → 0.6.2

## [0.6.1] - 2026-01-26

### Bug Fixes
- Incorrect values (#333)

### Dependencies
- *(deps)* Update pre-commit hook pycqa/bandit to v1.9.2 (#339)
- *(deps)* Lock file maintenance (#378)
- *(deps)* Update pre-commit hook pycqa/bandit to v1.9.3 (#380)
- *(deps)* Update actions/attest-build-provenance action to v3 (#381)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.14.14 (#394)
- *(deps)* Lock file maintenance (#396)
- *(deps)* Update dependency pandas to v3 (#395)
- *(deps)* Lock file maintenance (#397)
- *(deps)* Lock file maintenance (#398)
- *(deps)* Lock file maintenance (#413)

### Maintenance
- Chore(deps-dev)(deps-dev): bump marimo in the python-dependencies group (#334)

### Other Changes
- Add hypothesis dependency to tests requirements (#322)
- Add bandit security linter to pre-commit hooks (#329)
- Add docs-coverage target using interrogate (#331)
- Add B, C4, SIM, PT, RUF, S, ERA, T10, TRY, ICN, PIE, PL rule sets to ruff.toml (#327)
- Create rhiza_security.yml (#324)
- Add performance benchmarks workflow (#323)
- Add mypy hook for type checking in pre-commit (#325)
- Group prs dependabot (#332)
- Remove mypy hook from .pre-commit-config.yaml (#337)
- Ensure workflow names for rhiza start with rhiza (#335)
- Remove private condition (#340)
- Improve ruff.toml readability with one rule per row (#346)
- Revisit rhiza notebook (#347)
- Add comprehensive repository quality analysis (#352)
- Add comprehensive glossary of Rhiza-specific terms (#356)
- Add SECURITY.md with vulnerability reporting process (#354)
- Add quick reference card for common Rhiza operations (#358)
- Tighten dev dependency version constraints (#355)
- Document purpose of each dev dependency (#357)
- Update analysis.md: score improved 8.8 → 9.4
- Add architecture diagrams with mermaid (#359)
- Add demo recording instructions and scripts (#360)
- Update analysis.md: score improved 9.4 → 9.5
- Remove unnecessary mo parameter from app cells in rhiza.py (#362)
- Add unit tests for version_matrix.py and check_workflow_names.py
- Fmt
- Add custom exceptions and tests for version_matrix.py (#349)
- Harden release.sh with dry-run flag and shellcheck fixes (#350)
- Add simple "Hello, World!" script in `hello` module
- Hello (#365)
- Update analysis.md: score improved 9.5 → 9.6
- Update analysis.md: Dependency Management 9 → 10
- Update analysis.md: Shell Scripts 9 → 10
- Add benchmark regression detection to CI
- Update analysis.md: Test Coverage 9→10, CI/CD 9→10
- Simplify benchmark workflow paths and remove redundant install step in CI
- Add conditional check for benchmarks.json in benchmark workflow
- Enable full shellcheck validation in actionlint (#361)
- Propagate UV_EXTRA_INDEX_URL to workflows invoking make install (#370)
- Mypy (#367)
- Add mypy CI workflow and update analysis to 10/10
- Update ruff.toml (#374)
- Set UV_EXTRA_INDEX_URL in CI workflow (#376)
- Add SLSA provenance attestations to release workflow (#353)
- Deactivate rhiza_mypy for now (#379)
- Apply coverage threshold only when SOURCE_FOLDER exists (#383)
- Update-global-git-url for orgs (#384)
- Extend asserts in test_notebooks.py to cover marimo sandbox setup error (#387)
- Simplify pdocs build for logo (#390)
- Allow configurable code coverage (#388)
- Specify Python version for deptry, mypy and fmt commands (#385)
- Use rhiza pr summarise (#366)
- Ensure pr-description doesn't get committed (#392)
- Make marimo run cwd consitent in make and tests (#391)
- Add io.shields coverage badge JSON generation to book target (#400)
- Delete book/marimo/notebooks/dummy.py
- Fix `make book` failure when marimo folder absent (#402)
- 405 what if there is no book folder (#406)
- Simplify release (#418)
- Bump version 0.6.0 → 0.6.1

## [0.6.0] - 2026-01-16

### Bug Fixes
- Copilot install (#262)
- Fix make customisations (#261)

### Dependencies
- *(deps)* Lock file maintenance (#231)
- *(deps)* Update dependency astral-sh/uv to v0.9.22 (#241)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.22 (#242)
- *(deps)* Update dependency astral-sh/uv to v0.9.24 (#254)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.24 (#255)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.14.11 (#256)
- *(deps)* Lock file maintenance (#288)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.26 (#319)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.14.13 (#320)
- *(deps)* Update dependency astral-sh/uv to v0.9.26 (#318)

### Maintenance
- Chore(deps-dev)(deps-dev): bump plotly from 6.5.1 to 6.5.2 (#314)

### Other Changes
- Vmove customisations to allow better customisability (#223)
- If repo is rhiza-* then this wouldn't work (#230)
- Makefile agentics and improvements (#229)
- Update Makefile.agentic
- Update Makefile.agentic (#233)
- Update renovate.json (#235)
- Update documentation (#238)
- Remove GITLAB_CI.md from root level (#240)
- Ensure commit on bump and update lock (#245)
- Add headline/slogan (#246)
- Create dedicated rhiza makefile (#248)
- Add tests for validating bash examples in README.md (#249)
- Remove redundant install-dev-deps.sh script (#258)
- Update pre-commit workflow to use `make fmt` and adjust Makefile to a… (#259)
- Configure deptry package-to-module name mappings (#264)
- Move RHIZA_LOGO and print-logo from central Makefile to Makefile.rhiza (#266)
- Fix Workflow Configuration section: document .python-version, clarify PAT_TOKEN, fix template path, remove obsolete variables (#268)
- Clean up (#280)
- Add GitLab CI/CD section to README with pointer to .gitlab/README.md (#275)
- Add presentation section to README.md (#277)
- Consolidate documentation customization content in book/README.md (#279)
- Consolidate devcontainer documentation into .devcontainer/README.md (#273)
- Add typer dependency to tools.txt
- Update github tools in devcontainer (#287)
- Add docker make & align python versions
- Default version to avoid warning (#289)
- Replace generate-coverage-badge.sh with Python utility using typer (#284)
- Replace update-readme-help.sh with uvx rhiza-tools command (#291)
- Replace local generate_coverage_badge.py with rhiza-tools command (#293)
- Remove broken update-readme & force rhiza-tools 0.2.0 (#294)
- Add Makefile tab indentation rules to .editorconfig (#299)
- More power to the makefile (#296)
- Introducing marimo.mk
- Convergence make and ci/cd (#297)
- Move agentic make (#304)
- User overrides included in .rhiza/rhiza.mk (#309)
- Simplify README.md flow and structure (794 → 470 lines) (#308)
- Use UK english instead of US english (#311)
- Use uv package ecosystem (#313)
- Add _benchmarks to .gitignore (#317)
- Rename and align workflow display names (github) (#316)
- Bump version 0.5.0 → 0.6.0

## [0.5.0] - 2026-01-03

### Other Changes
- 199 revisit deptry (#200)
- Establish .rhiza/requirements folder for dev dependencies (#204)
- 215 move to dependency groups (#216)
- Add pytest-mock and benchmark dependencies
- 215 move to dependency groups (#217)
- Move to rhiza-tools for bump (#218)
- Update version requirement for rhiza tools (#220)

## [0.4.1] - 2026-01-01

### Bug Fixes
- Fix broken deptry test (#161)

### Dependencies
- *(deps)* Lock file maintenance (#164)
- *(deps)* Update dependency astral-sh/uv to v0.9.21 (#174)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.21 (#175)
- *(deps)* Update pre-commit hook rhysd/actionlint to v1.7.10 (#176)

### Other Changes
- Delete SECURITY.md
- Reduce the action (#150)
- Remove redundant tests for install target logic and update expected paths and script descriptions in tests
- No action (#153)
- Add GitLab CI/CD workflows with feature parity to GitHub Actions (#155)
- Add Marimo job template for testing notebooks in gitlab wing
- Refactor Marimo CI workflow for gitlab better clarity
- Remove devcontainer gitlab (#160)
- Refactor clean target in Makefile
- Update deptry command to check for 'src' directory
- Create rhiza_codeql.yml (#163)
- Update rhiza_codeql.yml
- Fix duplicate workflow runs on PR branches (#173)
- 169 marimo notebooks not erroring at build stage in the event of failure (#172)
- Several README.md files updated for GitHub (#165)
- Cleanup badges (#178)
- Add CodeFactor badge to README (#182)
- Fix all Bandit S607 security warnings by using absolute paths for executables in tests (#184)
- Add python-dotenv dependency for tests (#180)
- Fix subprocess call using partial executable path in test_release_script.py (#186)
- Fix SC2181: check exit code directly in bump.sh (#188)
- Coverage number (#191)
- Skip validate/sync targets in rhiza repository (#193)
- Revisit gitlab workflows (#166)
- Remove src folder (#196)
- Remove coverage badge from README
- 167 dealing with env files (#197)

## [0.4.0] - 2025-12-26

### Other Changes
- Fix typo in README.md (#140)
- Update TOKEN_SETUP.md path in rhiza_sync.yml (#141)
- Update README with new test script descriptions (#143)
- Moving dependabot and renovate (#149)
- Establish .rhiza folder for platform-agnostic CI/CD infrastructure (#145)

## [0.3.2] - 2025-12-25

### Other Changes
- Ensure correct rhiza version for sync (#130)
- Add validate to the makefile interface (will fail for templates) (#131)
- Move .github/actions to .github/rhiza/actions folder (#129)
- Reorganize GitHub configuration under .github/rhiza namespace (#133)
- Move workflow files to .github/workflows/ with rhiza_ prefix (#135)
- Improve make install (#137)
- ,gitignore also ignoring .DS_Store files?

## [0.3.1] - 2025-12-24

### Bug Fixes
- *(deps)* Update dependency pre-commit to v4.5.1 (#67)

### Dependencies
- *(deps)* Update dependency astral-sh/uv to v0.9.18 (#63)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.18 (#64)
- *(deps)* Update jebel-quant/sync_template action to v0.4.3 (#65)
- *(deps)* Lock file maintenance (#66)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.14.10 (#73)
- *(deps)* Lock file maintenance (#90)

### Maintenance
- Test the structure and files with rhiza (#68)

### Other Changes
- Improve API docs (#55)
- Fix version (#56)
- Add 'Private :: Do Not Upload' classifier
- 57 remove the copier support (#58)
- Add MakefileTools extension to devcontainer (#61)
- Update sync target to install-uv and change command
- Sync without sync_template but with rhiza
- Rhiza without the attempted branch deletion
- Add CONFIG.md to GitHub directory (#71)
- Force materialization in sync target
- Remove sync.sh existence check from tests
- Merge pull request #72 from Jebel-Quant/tschm-patch-1
- Don't build the package if [build-system] is missing (#60)
- Repo naming detail (#77)
- Fix pdoc import failure when package metadata unavailable (#76)
- Add comprehensive repository analysis with 9.0/10 rating (#79)
- Add inline comments explaining complex logic in scripts (#81)
- Presentation (#87)
- Add PRESENTATION.md with Marp slides introducing the repository (#89)
- Fix Marp server mode to accept directory instead of file (#92)
- Filter workflow badges to main branch only (#101)
- Update badge links in README.md (#104)
- Add workflow (#86)
- Fix sync workflow PR creation on scheduled runs (#105)
- Add Dependabot configuration for automated dependency updates (#98)
- Update security.yml (#112)
- Split Makefile into modular components by functional area (#107)
- New sync (#110)
- Delete .github/template.yml
- Do not use a Marimo folder in the template (too much hassle to avoid overwriting it)
- Prevent validation job in rhiza repository
- Add benchmark target to Makefile.tests (#114)
- Refactor sync workflow by removing unnecessary steps (#113)
- Ignore benchmark folder by default when running make test (#117)
- Add fallback targets for book-related Make commands when book/ folder is missing (#116)
- Move benchmark init and update GitHub folder structure (#118)
- Folder structure (#122)
- Add README.md to presentation folder with Marp usage documentation (#121)
- Remove inaccurate MAKEFILE_GUIDE.md
- Disable Docker dependency updates
- Add comprehensive Marimo showcase notebook (#127)
- Delete .github/workflows/security.yml

## [0.3.0] - 2025-12-16

### Other Changes
- Remove startup.sh (#40)
- Run in headless with no token (#42)
- More-tests (#43)
- 44 remove src and dedicated test cli commands test (#45)
- Jazzup landing page (#46)

## [0.2.0] - 2025-12-16

### Other Changes
- Materialize (#38)

## [0.1.0] - 2025-12-16

### Dependencies
- *(deps)* Lock file maintenance (#37)

### Other Changes
- Add inject_rhiza.sh for automated repository integration (#31)

## [0.0.3] - 2025-12-16

### Other Changes
- Remove 'Private :: Do Not Upload' classifier
- 33 remove the addpy nonsense (#34)

## [0.0.2] - 2025-12-16

### Other Changes
- Hello script. Try with uv run hello
- Fmt

## [0.0.1] - 2025-12-16

### Bug Fixes
- Fixtures in test_env
- Fix the action?
- Fix action?
- Fixing test_env
- Fixing broken test if no pyproject file
- Fixing linting problem
- Fixing export of notebooks to html
- *(deps)* Update dependency marimo to v0.17.8 (#137)
- *(deps)* Update dependency pytest to v9 (#140)
- *(deps)* Update dependency pre-commit to v4.5.0 (#150)
- *(deps)* Update dependency marimo to v0.18.0 (#149)
- Fixing the tests if not executed from the project_root folder
- Fix forgotten \
- *(deps)* Update dependency marimo to v0.18.1 (#169)
- Fix test_release_script? (#211)
- *(deps)* Update dependency marimo to v0.18.2 (#225)
- Fix when tag can't be signed (#240)
- *(deps)* Update dependency marimo to v0.18.3 (#252)
- *(deps)* Update dependency pytest to v9.0.2 (#260)
- *(deps)* Update dependency marimo to v0.18.4 (#297)

### Dependencies
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.12.4
- *(deps)* Update tschm/cradle action to v0.3.02 (#4)
- *(deps)* Update dependency python to 3.13
- *(deps)* Update tschm/cradle action to v0.3.04
- *(deps)* Update peter-evans/create-pull-request action to v7
- *(deps)* Update tschm/.config-templates action to v0.1.6 (#8)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.12.5
- *(deps)* Update tschm/cradle action to v0.3.05
- *(deps)* Update tschm/.config-templates action to v0.1.7 (#12)
- *(deps)* Update tschm/cradle action to v0.3.06 (#13)
- *(deps)* Update tschm/.config-templates action to v0.1.8
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.12.7
- *(deps)* Update pre-commit hook crate-ci/typos to v1.35.1 (#16)
- *(deps)* Update actions/download-artifact action to v5
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.12.8 (#25)
- *(deps)* Update tschm/.config-templates action to v0.3.4 (#17)
- *(deps)* Update pre-commit hook pre-commit/pre-commit-hooks to v6
- *(deps)* Update tschm/.config-templates action to v0.4.6
- *(deps)* Update actions/checkout action to v5
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.12.9
- *(deps)* Update pre-commit hook python-jsonschema/check-jsonschema to v0.33.3 (#50)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.12.10
- *(deps)* Update actions/upload-pages-artifact action to v4
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.12.11 (#58)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.12.12
- *(deps)* Update softprops/action-gh-release action to v2.3.3 (#60)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.13.0
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.13.1 (#70)
- *(deps)* Update pre-commit hook python-jsonschema/check-jsonschema to v0.34.0 (#71)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.13.2 (#85)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.13.3 (#89)
- *(deps)* Update softprops/action-gh-release action to v2.4.0 (#90)
- *(deps)* Update astral-sh/setup-uv action to v7 (#92)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.14.0 (#91)
- *(deps)* Update pre-commit hook python-jsonschema/check-jsonschema to v0.34.1 (#94)
- *(deps)* Update softprops/action-gh-release action to v2.4.1 (#97)
- *(deps)* Update pre-commit hook rhysd/actionlint to v1.7.8 (#95)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.14.1 (#99)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.4 (#102)
- *(deps)* Update actions/setup-python action to v6 (#104)
- *(deps)* Update dependency python to 3.14 (#111)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.5 (#110)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.14.2 (#114)
- *(deps)* Update github artifact actions (#118)
- *(deps)* Update mcr.microsoft.com/devcontainers/python docker tag to v3.14 (#112)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.6 (#119)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.14.3 (#122)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.7 (#121)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.14.4 (#125)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.8 (#126)
- *(deps)* Update softprops/action-gh-release action to v2.4.2 (#127)
- *(deps)* Update pre-commit hook python-jsonschema/check-jsonschema to v0.35.0 (#128)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.9 (#129)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.14.5 (#130)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.10 (#136)
- *(deps)* Update pre-commit hook igorshubovych/markdownlint-cli to v0.46.0 (#139)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.10 (#141)
- *(deps)* Update hadolint/hadolint-action action to v3.3.0 (#138)
- *(deps)* Update python docker tag to v3.14 (#142)
- *(deps)* Lock file maintenance (#143)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.11 (#146)
- *(deps)* Update pre-commit hook rhysd/actionlint to v1.7.9 (#148)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.14.6 (#147)
- *(deps)* Update actions/checkout action to v6 (#151)
- *(deps)* Lock file maintenance (#152)
- *(deps)* Lock file maintenance (#170)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.13 (#168)
- *(deps)* Update dependency python to 3.14
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.14.7 (#179)
- *(deps)* Update actions/checkout action to v6 (#181)
- *(deps)* Update actions/setup-python action to v6 (#182)
- *(deps)* Lock file maintenance (#183)
- *(deps)* Update softprops/action-gh-release action to v2.5.0 (#199)
- *(deps)* Lock file maintenance (#200)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.14 (#201)
- *(deps)* Lock file maintenance (#202)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.15 (#213)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.14.8 (#237)
- *(deps)* Lock file maintenance (#253)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.16 (#259)
- *(deps)* Lock file maintenance (#275)
- *(deps)* Update ghcr.io/astral-sh/uv docker tag to v0.9.17 (#296)
- *(deps)* Lock file maintenance (#298)
- *(deps)* Update pre-commit hook igorshubovych/markdownlint-cli to v0.47.0 (#305)
- *(deps)* Update pre-commit hook astral-sh/ruff-pre-commit to v0.14.9 (#306)
- *(deps)* Lock file maintenance (#307)
- *(deps)* Update github artifact actions (#316)
- *(deps)* Update pre-commit hook python-jsonschema/check-jsonschema to v0.36.0 (#29)

### Maintenance
- Test env again
- Build step
- Build only if there is a pyproject file
- Testing notebooks
- Testing notebooks
- Build the book with make book
- Test the Makefile
- Test taskfile
- Tests and linting
- Test_taskfile.py make sure stdout and stderr are str
- Ci with setup-project action
- Refactor some workflows
- Refactor some workflows
- Refactor some workflows
- Build explicitly without the deps construct
- Testing README (#144)
- Test
- Testing notebooks (#6)

### Other Changes
- Initial commit
- Update .gitignore
- Remove README
- Generic ci.yml
- Generic ci.yml
- Generic pre-commit
- Generic pre-commit
- Renovate
- Renovate
- Release job
- Update .gitignore
- Deptry and devcontainer
- Deptry and devcontainer
- CODE of CONDUCT and CONTRIBUTING
- Makefile
- Makefile with docs
- Editorconfig
- Update CONTRIBUTING.md
- Update CONTRIBUTING.md
- Update pre-commit.yml
- Editorconfig
- Update CONTRIBUTING.md
- Editorconfig
- Update file
- Update file
- Ruff.toml
- Update test_env.py
- Release
- Release
- Ruff more details
- Robuster Makefile
- Ruff more details
- Unsafe fixes
- Pydocstyle
- Merge pull request #2 from tschm/renovate/astral-sh-ruff-pre-commit-0.x
- Clear uv
- Manual tag
- Manual tag
- Manual tag
- Release job
- Release job
- Release job
- Update release.yml
- Update release.yml
- Runner for gh-release
- Gh release without artifacts
- Comments
- Potential fix for code scanning alert no. 1: Workflow does not contain permissions
- Merge pull request #3 from tschm/alert-autofix-1
- Merge pull request #5 from tschm/renovate/python-3.x
- Update workflow
- Towards a workflow
- Updater workflow
- Update with commit
- Remove update
- Update
- Update script
- Merge pull request #6 from tschm/renovate/tschm-cradle-0.x
- Update script
- Rename to up.sh
- Up script
- Up script
- Remove update
- No need to remove the script in the sync workflow
- Script
- Dedicated action
- Sync workflow
- Update
- Towards using the PAT token
- Update sync.yml
- Dealing with token gymnastics
- Update sync.yml
- Merge pull request #7 from tschm/renovate/peter-evans-create-pull-request-7.x
- Fmt
- Workflow dispatch for sync job
- Enhance Makefile and include generic test_docs
- Update sync.yml
- Addressing some tests
- Header in most files
- No hyperlinks in md
- Pre-commit-config
- Merge pull request #10 from tschm/renovate/astral-sh-ruff-pre-commit-0.x
- Merge pull request #11 from tschm/renovate/tschm-cradle-0.x
- Update book.yml
- Execute book only if pushed to main or master
- Revisited Contributing guide
- Deptry job
- Update Makefile
- Merge pull request #15 from tschm/renovate/tschm-.config-templates-0.x
- Merge pull request #14 from tschm/renovate/astral-sh-ruff-pre-commit-0.x
- Encoding of README
- Find the project root
- Refactor workflows and Makefile for consistent `pyproject.toml` checks and improved clarity
- Remove typo pre-commit action
- Upload everything as there is not pyproject.toml
- Handle missing `dist/` directory during upload in release workflow
- Handle missing `dist/` directory during upload in release workflow
- Update release.yml
- Handle missing `dist/` directory during upload in release workflow
- Handle missing `dist/` directory during upload in release workflow
- Update sync
- Update .gitignore
- Problem in release
- Problem in release
- Problem in release
- Problem in release
- Devcontainer revisited
- Update sync.yml
- Merge pull request #18 from tschm/renovate/major-github-artifact-actions
- Robuster Makefile
- With make lint and make fmt
- Deptry with makefile
- Deptry
- Potential fix for code scanning alert no. 4: Workflow does not contain permissions
- Merge pull request #19 from tschm/making
- Make docs and make test
- Merge pull request #21 from tschm/making
- Use make build
- CI pointing to tests
- Remove the juggling of the .env file
- Sync with a modern version
- Merge pull request #22 from tschm/make-release
- Updated Makefile
- Updated Makefile
- Updated Makefile
- Updated Makefile
- Updated Makefile
- Updated Makefile
- Merge pull request #23 from tschm/newMakefile
- Merge pull request #24 from tschm/make-release
- Updated Makefile
- Updated Makefile
- Updated Makefile
- Remove src folder
- Use code of conduct from chebpy and corrections in ruff.toml and execute book only when on pushing on main
- Fmt
- Fixing Makefile
- Taskfiles
- Phasing out the Makefile
- Phasing out the Makefile
- Use task instead of make
- Use task instead of make
- Use task instead of make
- Use task instead of make
- Use task instead of make
- Use task instead of make
- Fmt
- Use task instead of make
- Use task instead of make
- Add uv/uvx to path
- Use task instead of make
- Install uv/uvx
- Quality tasks
- Deptry workflow
- Quality taskfile
- Deptry workflow only if there is a pyproject file
- Update of workflows
- Updated taskfile without test file
- Updated taskfile without test file
- Updated taskfile without test file
- Installing task and uv in marimo.yml
- Update sync.yml
- Setting missing permissions
- Update sync.yml
- Merge pull request #26 from tschm/renovate/pre-commit-pre-commit-hooks-6.x
- Moving taskfiles
- Don't create README
- Updated test_taskfile
- Update Taskfile.yml
- Don't create README
- Bring back a small Makefile
- Release job was missing task setup
- Install task
- Run tests now?
- Run tests now?
- Run tests now?
- Run tests now?
- Run tests now?
- More testing
- Update action.yml
- Merge pull request #27 from tschm/renovate/tschm-.config-templates-0.x
- README
- README
- Update ci.yml
- Sync
- Merge pull request #28 from tschm/renovate/actions-checkout-5.x
- Ignore .output
- Merge pull request #32 from tschm/30-ignore-outputtxt
- Marimo results only for topfolder
- Merge pull request #33 from tschm/31-in-marimo-loop
- Update .gitignore
- Update cleanup.yml
- Ruff ignored for {{ }}
- Merge pull request #39 from tschm/renovate/astral-sh-ruff-pre-commit-0.x
- Update CONTRIBUTING.md
- Merge pull request #42 from tschm/tschm-patch-2
- Update CODE_OF_CONDUCT.md
- Merge pull request #40 from tschm/tschm-patch-1
- Robuster message check
- Remove the skipped test
- Remove the skipped test
- Merge pull request #44 from tschm/41-robustly-the-test-task-files
- Update marimo.yml
- Merge pull request #43 from tschm/tschm-patch-3
- Update test_taskfile.py
- Merge pull request #46 from tschm/tschm-patch-3
- Update docs.yml
- Update .github/taskfiles/docs.yml
- Merge pull request #45 from tschm/tschm-patch-2
- Remove obsolete empty line
- Robuster cleanup and docs
- Wording in CONTRIBUTING
- Fmt
- 📝 Add docstrings to `cleanup-and-docs`
- Merge pull request #49 from tschm/coderabbitai/docstrings/dff6bf1
- Fmt
- Cleanup bring back the r
- Merge pull request #48 from tschm/cleanup-and-docs
- Remove old code patch
- Remove outdated comment
- Render the project
- Render the project
- Do not use token in action
- Do not use token in action
- Do not reinstall task?
- Merge pull request #52 from tschm/51-introduce-the-render-step
- Update docs.yml
- Cleaning steps
- Cleaning steps
- Update .github/taskfiles/build.yml
- Cleaning steps
- Token?
- Obsolete "and"
- README corrections
- Merge pull request #53 from tschm/cleaning
- Merge pull request #54 from tschm/renovate/astral-sh-ruff-pre-commit-0.x
- Merge pull request #55 from tschm/renovate/actions-upload-pages-artifact-4.x
- Support lfs
- Support lfs
- Merge pull request #56 from tschm/cleaning
- Update config templates action reference
- Merge pull request #57 from markrichardson/patch-1
- Change target Python version from py312 to py311
- Enable LFS support in checkout action
- Merge pull request #59 from tschm/renovate/astral-sh-ruff-pre-commit-0.x
- Lfs support in book
- Merge pull request #61 from tschm/cleaning
- Moving taskfiles out of .github folder
- Renovate file for Gitlab
- Remove the .gitignore file
- Update .editorconfig
- Don't copy Gitlab material
- Ignore .idea folder
- README also for Gitlab
- Fmt issues
- Fmt
- Update .gitlab-ci.yml
- Update .gitlab/ci-templates/sync-config-templates.yml
- Remove files when extracting for Gitlab
- Merge pull request #63 from tschm/towardsGitlab
- Merge pull request #62 from tschm/renovate/astral-sh-ruff-pre-commit-0.x
- Cleaning obsolete stuff
- Fmt
- Merge pull request #64 from tschm/updateTestTaskfile
- Comment out build and info print commands
- Add dependencies to quality tasks in YAML file
- Update taskfiles/quality.yml
- Merge pull request #67 from tschm/tschm-patch-2
- Update build command to use 'uvx' instead of 'uv'
- Merge pull request #66 from tschm/tschm-patch-1
- Include permissions for workflow actions (#69)
- Add error handling to build command
- Add PATH variable to Taskfile.yml
- Remove PATH export in build.yml
- Refactor SOURCE_FOLDER assignment in quality.yml
- Add -s flag for quieter Task operations (#74)
- Improve .devcontainer config (#72)
- More devcontainer config (#75)
- 79 remove gitlab support for now (#80)
- 77 action with explicit devcontainer copy (#78)
- Updated README (#87)
- Update token in sync.yml to use GITHUB_TOKEN
- Update CI and Release badge links in README
- Update README.md
- No longer use the PAT_TOKEN
- Actually PAT_TOKEN needed
- Run book with push to default_branch
- Run book with push to main or master
- Correct outdated comment
- If script header is detected
- Watch out for # /// script
- Skip sync job for self-referential .config-templates repo
- Merge remote-tracking branch 'origin/main'
- Merge remote-tracking branch 'origin/main'
- Install task locally per repo
- Update last updated date in README
- Install uv/uvx also in the same bin folder as task
- Install uv/uvx also in the same bin folder as task
- Install uv/uvx also in the same bin folder as task
- Install uv/uvx also in the same bin folder as task
- Linting corrected
- Tree bin
- Explicit builds in docs
- Install from Makefile
- Explicit path
- Potential fix for code scanning alert no. 7: Workflow does not contain permissions (#93)
- Install explicitly
- Explicit install in setup
- Cosmetics
- Setup using ./bin/uv
- Extend uv sync --all-extras (#96)
- Extend triggers to work on fork PRs
- Improve descriptions
- Be explicit wrt to branches. Format
- Merge pull request #100 from tschm/ci-from-fork
- Revisit linting (#98)
- Fix badge formatting for Python version in README (#105)
- Put ./bin into Path for GitHub (#107)
- Update ruff.toml to ignore specific pydocstyle rules (#108)
- Add conditional requirements installation in CI (#109)
- Robustify some jobs (#113)
- Update ci.yml
- Remove './' from uvx command in deptry.yml (#117)
- Refactor virtual environment setup in build.yml (#115)
- Update Python version badge in README (#120)
- Remove task install from devcontainer (#123)
- Extend pydocstyle selection for docstrings
- Upgrade sync_template to v0.4.1
- Update last updated date in README
- Update startup script for Marimo installation (#124)
- Simple structure check
- Simple structure check
- Simple structure check
- Readme (#132)
- Update README for Python code block formatting
- Merge remote-tracking branch 'origin/main'
- Readme2 (#133)
- Merge remote-tracking branch 'origin/main'
- Revisit comments
- Revisit comments
- Add example (#134)
- Docker (#135)
- Enable the docckerfile manager for renovate
- Update Dockerfile
- Remove Release badge from README
- Change last updated date to November 20, 2025
- Test readme (#145)
- Update test_readme.py
- Fmt
- Added UV_NO_MODIFY_PATH as True to avoid mutating users shell on install (#153)
- Protect main and master  via settings.yml
- Failing test. Can i commit?
- Enforce also for admins
- Commit broken test
- Settings
- Delete tests/test_pseudo.py
- Add initial test for pseudo functionality
- Remove pseudo test
- Do not use automerge as standard in sync.yml (#158)
- Install jq and libatomic1? (#159)
- Don't push to pypi (#161)
- No env (#162)
- Don't push to pypi
- Add abort step for PyPI publish condition
- Remove abort step for PyPI publish
- Refactor .env variable loading in release workflow
- Remove PUBLISH_TO_PYPI abort step from workflow
- Don't push to pypi (#163)
- Update deployment condition for GitHub Pages
- Add 'Private :: Do Not Upload' classifier (#164)
- 165 remove task (#166)
- Extract hardcoded bin paths into Makefile variables (#171)
- Add optional build.sh hook for downstream repos in book workflow (#173)
- Use uppercase for release name (#175)
- Add devcontainer CICD workflow
- Merge branch 'main' into add-devcontainer-workflow
- Add branch filters to push trigger
- Use consistent username for GHCR authentication
- Merge pull request #174 from HarryCampion/add-devcontainer-workflow
- Ensure ci runs if changes to workflows too
- Add good practice comments (#176)
- Potential fix for code scanning alert no. 8: Workflow does not contain permissions (#178)
- Add devcontainer to release cycle and improve release workflow (#177)
- Merge branch 'main' into renovate/python-3.x
- Merge pull request #180 from tschm/renovate/python-3.x
- Merge branch 'tschm:main' into update-workflow-paths
- Packages write required for publish
- Simplify push
- Allow custom feed publishing
- Improve release flow
- Draft releases are allowed
- Improve release logic
- Remove unnecessary publish artifact to release, adds complexity
- Make 'finalise-release' conditions more explicit
- Merge pull request #184 from HarryCampion/update-workflow-paths
- Fix README file references and update include list (#186)
- Misleading comment
- Potential fix for code scanning alert no. 9: Workflow does not contain permissions (#187)
- Update README.md
- Create test_docstrings.py (#197)
- Release auto bumping (#195)
- Fix release script for conflicting tag (#203)
- Add new extensions to devcontainer (#205)
- Reorganize scripts and implement two-step release process (#206)
- Make pdoc great again (#212)
- Add make sync target for manual template synchronization (#217)
- Add backup for sync script and improve directory handling
- Add debugger tools for invoking custom scripts (#222)
- Sign release tags using GPG (-s flag) (#221)
- Add configurable Python version control for workflows (#216)
- Move .dockerignore into docker/ folder  (#218)
- Don't upload the artifacts at all for the GitHub release (#194)
- Update README for releasing and versioning section
- Update README for GitHub actions and workflows (#226)
- Mock gpg (#224)
- Add default Python version to setup action
- 228 address the 313 problem again (#229)
- Fix nested file exclusions in template sync (#231)
- 239 python max version (#241)
- Modify exclude note in customization scripts (#250)
- Use logging across all tests (#251)
- Separate bump and release into distinct scripts (#256)
- Use var for deployment, defaults true and will continue on error if private repo for example fails (#257)
- Add GitHub Codespaces launch badge (#267)
- Add GitHub Codespaces badge to README
- Forgive if there is no pyproject.toml (as for example in the early st… (#249)
- Moving the tests into a separate folder within tests (#262)
- Sync with sync (#264)
- Update README and CONTRIBUTING to reflect interactive release process (#270)
- Logging (#271)
- Read pythoin version as JSON (#273)
- Bring fixtures needed by test_config_templates into test_config... (#279)
- Allow customisations for pdocs (#276)
- Fix typo in pytest.ini comment (#283)
- Remove test scripts from .gitignore (#284)
- Replace assertions with warnings in test_structure for missing files/folders (#286)
- Auto-generate Makefile help output in README (#290)
- Handle missing Makefile help section in update-readme-help.sh (#292)
- Remove gpg signing tests (#295)
- Allow UV_EXTRA_INDEX_URL to be passed through (#294)
- Replace uv installation with setup-uv action (#311)
- Set working directory for subprocess execution (#309)
- Rename project from Config Templates to Rhiza (#1)
- Config-templates still in README and sync.sh (#5)
- Normalize organization name to lowercase in repository references (#8)
- More jebel-quant for Jebel-Quant
- Remove tests for conftest.py paritally
- 12 correct marimoyml (#13)
- Update test for repository root checks
- Add a logo and update readme (#14)
- Improve release output (#16)
- Simplify codespace (#17)
- Info for users (#24)
- Moving README.md into test_rhiza
- Extend available Templates (#25)
- Add comprehensive integration guide for existing projects (#23)
- Update README for sync mechanism instructions

<!-- generated by git-cliff -->
