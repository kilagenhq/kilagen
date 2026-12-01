# Changelog

Notable changes to the `kilagen` package.

This project follows [semantic versioning](https://semver.org).

## [Unreleased]

### Added

- `program/model/evidence.yml`, the evidence catalog: an optional file where each piece of evidence is declared once, with an id, a name and, when known, its freshness, owner, what it is expected to contain, its collector, its link and the day it was collected. `kilagen check` validates its shape, and fails when two entries share an id or an owner is not an existing role. `kilagen build` writes the catalog into `registry.json` under `model.evidence`. No requirement points at it yet.

## 0.1.0 - 2026-09-21

### Added

- The framework, the CLI and the dashboard.
- Compliance regulations: PCI DSS v4.0.1, ISO/IEC 27001, SOC 2, NIST CSF, ISO/IEC 27017, ISO/IEC 27018, CIS v8 and the HIPAA Security Rule.



