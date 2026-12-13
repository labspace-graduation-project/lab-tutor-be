# 010 - Pull request workflow

- Date: 2026-12-10
- Type: Agreement

## Summary

Create a dedicated branch from the latest `develop` for each change and submit completed work through a pull request into `develop`. Reserve `main` for reviewed releases.

## Context

The earlier workflow in [003](003-commit-and-push-workflow.md) called for focused commits and incremental pushes. The team now requires a review before completed work enters either shared branch.

## Outcome / Next steps

Use lowercase `type/short-description` branch names. Run the configured tests and lint, push the branch, and open a pull request describing the change, the reason, and how to test it. Link related work when available, share the branch and PR link, and leave the PR open for review. Open the first release PR from `develop` to `main` only when the project owner requests it.
