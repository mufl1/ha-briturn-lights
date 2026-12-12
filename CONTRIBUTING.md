# Contributing

Bug reports, compatibility reports, and pull requests are welcome.

## Before opening an issue

Check the README and [troubleshooting guide](docs/troubleshooting.md). For discovery problems, include the Home Assistant version, bulb model, whether manual setup works, and relevant error text. Remove credentials and unrelated private data from logs.

## Pull requests

- Keep the integration's domain as `briturn` so existing installations and entity IDs remain compatible.
- Keep runtime files inside `custom_components/briturn/`.
- Update translations and user documentation when behavior changes.
- Run Python compilation and JSON parsing locally when applicable. GitHub Actions run HACS validation and Home Assistant `hassfest` checks for pushes and pull requests.
- Describe the behavior change and how it was verified.

## Releases

- Keep `custom_components/briturn/manifest.json`, the changelog, and the Git tag on the same semantic version (for example, `0.1.6`).
- Push the version tag after the change is merged to `main`. The release workflow creates a GitHub release with generated notes.
- HACS installs the integration from the tagged repository source; a separate ZIP asset is not required.

## Compatibility reports

When reporting a new bulb variant, include its exact product/model name, protocol model byte if known, and which controls work. Do not post Wi-Fi credentials or unique device secrets.
