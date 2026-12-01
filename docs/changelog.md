## [v0.13.0] - 2026-12-01

- Shows progress and elapsed time for Git analysis, model batches, drafting, and validation.
- Offers to install compatible updates during interactive runs and verifies the installed version afterward.

[Full release notes](https://github.com/xjodoin/gptchangelog/blob/v0.13.0/CHANGELOG.md#v0130---2026-12-01)

## [v0.12.0] - 2026-11-30

- Bare `gptchangelog` now starts an interactive draft review in a terminal.
- After saving, you can commit the changelog, create a release branch, and push it with separate confirmations.

[Full release notes](https://github.com/xjodoin/gptchangelog/blob/v0.12.0/CHANGELOG.md#v0120---2026-11-30)

## [v0.11.0] - 2026-11-30

- Added PyPI update checks for local installations and the `gptchangelog check-update` command.
- Uses GPT-6 Luna for commit processing and GPT-6.2 Sol or GPT-6.2 Astra for release drafts.
- Preserves commit coverage when a hotfix is merged back into development and includes the resolved commit range in JSON.
- Verifies release artifacts against the tag before publishing.

[Full release notes](https://github.com/xjodoin/gptchangelog/blob/main/CHANGELOG.md#v0110---2026-11-30)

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


**v0.7.0 - 2024-10-29**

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

