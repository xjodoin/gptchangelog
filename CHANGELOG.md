# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

## [v0.13.2] - 2026-12-24

### 🐛 Bug Fixes

- Group related changes in every section, including Maintenance and Tests. Large releases are condensed in batches, with additional grouping passes when needed. The JSON output preserves each source commit ID and category.
- Recognize ticket prefixes when classifying commits, identify visual tests more accurately, and remove Git attribution trailers from release notes.
- Stop with a clear error if a record is too large or grouping cannot reduce the draft enough. This prevents oversized releases from being written as raw commit messages.

[Compare changes](https://github.com/xjodoin/gptchangelog/compare/v0.13.1...v0.13.2)

## [v0.13.1] - 2026-12-23

### 🐛 Bug Fixes

- Group related fixes by their effect on users and list CI fixes under CI/CD. The JSON output keeps every source commit ID.
- Preserve pending notes when a changelog starts with `## [Unreleased]` and has no document title.
- Recognize releases merged separately into development and production when both branches contain the same released changes.
- Allow 10 minutes for Codex to draft release notes while keeping the two-minute limit per commit batch. A local timeout now stops generation without restarting the same request.

### 📚 Documentation

- Updated the CLI walkthrough and made the website and repository share one release history.

[Compare changes](https://github.com/xjodoin/gptchangelog/compare/v0.13.0...v0.13.1)

## [v0.13.0] - 2026-12-01

### ✨ Features

- See live progress and elapsed time while reading Git history, processing commit batches, drafting release notes, and validating the result.
- Approve an available update from the interactive CLI. GPTChangelog runs the installation's package manager and verifies the resulting version.

[Compare changes](https://github.com/xjodoin/gptchangelog/compare/v0.12.0...v0.13.0)

## [v0.12.0] - 2026-11-30

### ✨ Features

- Run `gptchangelog` in a terminal to preview the release notes, optionally edit them, and save the changelog.
- After an interactive Markdown save, choose whether to commit only the changelog, create `release/<version>`, and push that branch to `origin`. Each Git prompt defaults to no.
- Use `gptchangelog generate --ui plain` for a prompt-free write. Dry runs and JSON output skip Git actions.

[Compare changes](https://github.com/xjodoin/gptchangelog/compare/v0.11.0...v0.12.0)

## [v0.11.0] - 2026-11-30

GPTChangelog now checks for updates and builds release notes from validated commit assignments.

### ✨ Features

- Check PyPI with `gptchangelog check-update`. Successful interactive runs check once a day and show how to upgrade when a compatible release is available.
- Process commit messages with GPT-6 Luna and draft the changelog with GPT-6.2 Sol or GPT-6.2 Astra through OpenAI or Codex.
- Include the resolved Git range and per-entry commit provenance in JSON output.

### 🐛 Bug Fixes

- Use integrated hotfix tags as release baselines while retaining development commits outside the published hotfix.
- Preserve commit bodies and breaking-change instructions and give distinct changes their own release-note topics.
- Return valid JSON for empty ranges, reject symlink output targets, and verify package metadata against the release tag before pushing.

[Compare changes](https://github.com/xjodoin/gptchangelog/compare/v0.10.1...v0.11.0)

## [v0.10.1] - 2025-10-01

[Compare changes](https://github.com/xjodoin/gptchangelog/compare/v0.10.0...v0.10.1)
Contributors: Xavier Jodoin

### 🔄 Changes
- Migrate CLI tooling to "uv" / "uvx": standardize how the project is run, tested, and built from the command line to give more consistent behavior across shells and environments.
- Improve command-line UI and prompts: present clearer, more consistent messages and command names so developers can run and debug the project with less guesswork.
- Advise verifying scripts and CI: recommend checking any custom scripts, CI pipelines, or automation that call previous run commands to confirm compatibility with the new "uv"/"uvx" invocations.

### 📚 Documentation
- Expand installation section in README to cover both "uv" and "uvx" usage: make setup instructions clearer and provide recommended invocations per environment and shell.
- Add cross-cutting developer docs: provide more onboarding material and usage guidance across backend, frontend, build, and config areas to reduce setup friction for new contributors and maintainers.
- Centralize build/config instructions: consolidate guidance so developers can find a single, consistent place for build and configuration steps.

### 🔧 Maintenance
- Clean up multi-component build/config details: align small configuration and build details across backend, frontend, and build scripts to improve long-term maintainability.
- Make non-user-facing adjustments that support the "uv"/"uvx" migration and documentation improvements.
- No breaking changes detected; most users do not need to take any action.
- Action recommended for CI / scripts: if you have custom automation that invokes the project directly, quickly verify and update those commands to the "uv"/"uvx" style described in the README. Migration effort is typically low (edit of an invocation or two).
- Where to look: see the updated README and docs for the exact command examples and environment-specific notes.


## [v0.10.0] - 2025-08-11

[Compare changes](https://github.com/xjodoin/gptchangelog/compare/v0.9.0...v0.10.0)
Contributors: Xavier Jodoin

### ✨ Features
- **Enhanced Changelog Generation**: Now supports internationalization (i18n) and additional customization options. Users can generate changelogs with GitHub compare URLs and contributors lists, improving transparency and collaboration. New CLI flags allow toggling features like emojis and custom section orders, providing greater flexibility in presentation.

### 📚 Documentation
- **SEO and Structure Improvements**: Enhanced documentation with improved metadata and structure to boost searchability and organization, making it easier for users to find and navigate content.
- **Template Resilience**: Improved robustness of documentation templates to prevent errors on pages lacking context, such as 404 pages, ensuring a smoother user experience.

### 🔧 Maintenance
- **Build Process Simplification**: Streamlined the build process by removing unnecessary plugins, reducing potential build issues and maintenance overhead.
- **Dependency Management**: Updated and cleaned up dependencies, contributing to a leaner and more efficient build environment, enhancing system stability and performance.


## [v0.9.0] - 2025-06-04

This release of GPTChangelog introduces significant enhancements to the changelog generation process, making it more user-friendly and efficient. Users will benefit from improved automation, documentation, and visualization capabilities.

### ✨ Features  
- **Release Automation**: Streamline your deployment workflow with our new release guide and automation script, reducing manual effort and minimizing errors in the release process.
- **Enhanced Changelog Generation**: Experience more accurate and insightful changelogs thanks to improved commit analysis and AI processing, making it easier to understand project updates.
- **Diagram Support**: Create dynamic and visually engaging documentation with new support for mermaid diagrams, enhancing the clarity and appeal of your project documentation.

### 🐛 Bug Fixes
- **Version Extraction**: Resolved an issue with version number extraction in our release script, ensuring compatibility with various versioning formats and preventing potential deployment errors.

### 📚 Documentation
- **Improved Clarity**: Updated the release guide to provide clearer instructions for changelog generation and user interaction, facilitating smoother contributions and project management.

### 🔧 Maintenance
- **Deployment Preparation**: Enhanced the deployment script to automatically install necessary build dependencies, ensuring a more reliable and seamless deployment process.
- **Code Refactoring**: Simplified version extraction logic in the release script, improving code readability and maintainability for future updates.

These updates collectively enhance the functionality, usability, and reliability of the GPTChangelog project, ensuring a smoother experience for both developers and end-users.

## [v0.8.0] - 2025-03-10

### ✨ Features
- Add logo in PNG and SVG formats for branding consistency and enhanced project visibility
- Simplify deployment script by removing setuptools and wheel installation, using `python -m build` for package building
- Enhance changelog generation by loading meta prompts from template files for improved clarity and structure
- Add `load_meta_prompt` function to read template files for dynamic prompt generation
- Enhance user feedback in CLI by replacing logger with rich console for better visibility

### 🐛 Bug Fixes
- Correct `rich` package version constraint from '=>' to '>=' for proper installation

### 🔄 Changes
- Improve changelog generation process with user confirmation for suggested version

### 📚 Documentation
- Add API reference documentation to improve usability
- Update README to enhance clarity, structure, and formatting of features and instructions

### 🔧 Maintenance
- Create `python-package.yml` for CI configuration
- Remove logo from documentation and configuration for a cleaner presentation


## [v0.7.0] - 2024-10-29

- **Features**
  - Replaced logger with rich console in `cli.py` to enhance user feedback and visibility.
  - Introduced user confirmation for suggested version in changelog generation and loaded meta prompts from templates in `openai_utils.py` for better clarity.
  - Added `load_meta_prompt` function in `utils.py` to enable dynamic prompt generation from template files.

- **Bug Fixes**
  - Corrected the version constraint for the rich library in `setup.cfg` from '=>' to '>=' to ensure proper installation.

## [0.6.0] - 2024-10-18

### Added
- Added deploy script and implemented project-specific configuration support for `gptchangelog`.
- Introduced utility functions for fetching commit messages to streamline changelog generation.
- Added functions for rendering prompts and estimating token usage to optimize OpenAI API calls.

### Changed
- Refactored main application logic to improve structure and error handling.
- Enhanced interactions for generating changelogs and versioning, optimizing accuracy and reliability.
- Updated README with additional features, installation, and usage instructions.
- Updated requirements and setup for better package management, removed deprecated `setup.py`, and reorganized project structure for clarity and maintainability.

## [0.5.1] - 2024-05-16

### Added
- Add progress output for batch processing in changelog generation.

### Changed
- Enhance README.md with features, installation, and usage details.

## [0.5.0] - 2024-05-16

### Changed
- Enhanced commit message structure.
- Updated installation instructions for gptchangelog.

## [v0.4.0] - 2023-11-22
### Changed
- Refactor code, improve commit message generation, and changelog wording.

## [v0.3.0] - 2023-11-22

### Changed
- Refactor changelog template
- Update package versions, template headers, and function refactoring

## [0.2.0] - 2023-04-14
### Changed
- Refactor changelog and version prompt templates

## [0.1.1] - 2023-04-13
### Bug Fixes
- Fix deploy

## [0.1.0] - 2023-04-13
### Added
- Initial release
