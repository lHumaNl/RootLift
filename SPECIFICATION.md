# RootLift — Technical Specification

**Version:** 2.0.0
**Status:** Draft
**Last Updated:** 2026-01-17

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Use Cases](#2-use-cases)
3. [Architecture](#3-architecture)
4. [Component Breakdown](#4-component-breakdown)
5. [Data Flow](#5-data-flow)
6. [Security Model](#6-security-model)
7. [CLI Specification](#7-cli-specification)
8. [Configuration File](#8-configuration-file)
   - 8.1 [Configuration Overview](#81-configuration-overview)
   - 8.2 [Configuration File Locations](#82-configuration-file-locations)
   - 8.3 [Complete Configuration Schema](#83-complete-configuration-schema)
   - 8.4 [Dynamic Path Selectors Reference](#84-dynamic-path-selectors-reference)
   - 8.5 [Path Templates](#85-path-templates)
   - 8.6 [Environment Variable Expansion](#86-environment-variable-expansion)
   - 8.7 [Configuration Precedence](#87-configuration-precedence)
   - 8.8 [Environment Variables Reference](#88-environment-variables-reference)
   - 8.9 [Configuration Validation](#89-configuration-validation)
   - 8.10 [Real-World Configuration Examples](#810-real-world-configuration-examples)
9. [Credentials Management](#9-credentials-management)
   - 9.1 [Overview: Two-File Architecture](#91-overview-two-file-architecture)
   - 9.2 [Credential Sources (Priority Order)](#92-credential-sources-priority-order)
   - 9.3 [Credentials File Format](#93-credentials-file-format)
   - 9.4 [Main Config with Credential References](#94-main-config-with-credential-references)
   - 9.5 [Credential Resolution Flow](#95-credential-resolution-flow)
   - 9.6 [Environment Variables for Credentials](#96-environment-variables-for-credentials)
   - 9.7 [Placeholder Syntax for Credentials](#97-placeholder-syntax-for-credentials)
   - 9.8 [Dynamic CLI Arguments](#98-dynamic-cli-arguments)
   - 9.9 [Placeholder Resolution Flow](#99-placeholder-resolution-flow)
   - 9.10 [Credentials Template Patterns](#910-credentials-template-patterns)
   - 9.11 [HashiCorp Vault Integration](#911-hashicorp-vault-integration)
   - 9.12 [AWS Secrets Manager Integration](#912-aws-secrets-manager-integration)
   - 9.13 [Credential Caching and Refresh](#913-credential-caching-and-refresh)
   - 9.14 [Multi-Host Credential Mapping Example](#914-multi-host-credential-mapping-example)
   - 9.15 [CI/CD Credential Injection Patterns](#915-cicd-credential-injection-patterns)
   - 9.16 [Security Best Practices for Credentials](#916-security-best-practices-for-credentials)
10. [Backend Selection Logic](#10-backend-selection-logic)
11. [Error Handling Strategy](#11-error-handling-strategy)
12. [Retry Strategy](#12-retry-strategy)
13. [Logging and Observability](#13-logging-and-observability)
14. [CI/CD Integration](#14-cicd-integration)
15. [n8n Integration](#15-n8n-integration)
16. [Packaging and Deployment](#16-packaging-and-deployment)
17. [Operational Limitations](#17-operational-limitations)
18. [Runtime Behavior](#18-runtime-behavior)
    - 18.1 [Graceful Shutdown](#181-graceful-shutdown)
    - 18.2 [File Locking](#182-file-locking)
    - 18.3 [Idempotency](#183-idempotency)
    - 18.4 [Disk Space Management](#184-disk-space-management)
    - 18.5 [Rate Limiting](#185-rate-limiting)
19. [Testing Strategy](#19-testing-strategy)
    - 19.1 [Test Pyramid](#191-test-pyramid)
    - 19.2 [Unit Tests](#192-unit-tests)
    - 19.3 [Integration Tests](#193-integration-tests)
    - 19.4 [End-to-End Tests](#194-end-to-end-tests)
    - 19.5 [Test Configuration](#195-test-configuration)
    - 19.6 [CI Test Pipeline](#196-ci-test-pipeline)
20. [Troubleshooting Guide](#20-troubleshooting-guide)
    - 20.1 [Common Errors and Solutions](#201-common-errors-and-solutions)
    - 20.2 [Debug Mode](#202-debug-mode)
    - 20.3 [Health Check Command](#203-health-check-command)
    - 20.4 [Common Mistakes](#204-common-mistakes)
21. [Compatibility Matrix](#21-compatibility-matrix)
    - 21.1 [Python Version Support](#211-python-version-support)
    - 21.2 [Operating System Support](#212-operating-system-support)
    - 21.3 [SSH Server Compatibility](#213-ssh-server-compatibility)
    - 21.4 [Dependency Versions](#214-dependency-versions)
    - 21.5 [rsync Compatibility](#215-rsync-compatibility)
22. [SDK / Library Mode](#22-sdk--library-mode)
    - 22.1 [Overview](#221-overview)
    - 22.2 [Python API](#222-python-api)
    - 22.3 [Event-Driven Interface](#223-event-driven-interface)
    - 22.4 [Custom Backends](#224-custom-backends)
23. [Plugin System](#23-plugin-system)
    - 23.1 [Plugin Architecture](#231-plugin-architecture)
    - 23.2 [Plugin Types](#232-plugin-types)
    - 23.3 [Plugin Development](#233-plugin-development)
    - 23.4 [Plugin Configuration](#234-plugin-configuration)
    - 23.5 [Plugin Installation](#235-plugin-installation)
24. [Configuration Migration](#24-configuration-migration)
    - 24.1 [Version Compatibility](#241-version-compatibility)
    - 24.2 [Migration Tool](#242-migration-tool)
    - 24.3 [Breaking Changes Policy](#243-breaking-changes-policy)
    - 24.4 [Config Changelog](#244-config-changelog)
25. [Future Extensions](#25-future-extensions-expanded)
    - 25.1 [Planned Features (v1.x)](#251-planned-features-v1x)
    - 25.2 [Potential Features (v2.x)](#252-potential-features-v2x)
    - 25.3 [SDK / Library Mode](#253-sdk--library-mode)
    - 25.4 [Plugin System](#254-plugin-system)
    - 25.5 [Integration Roadmap](#255-integration-roadmap)

---

## 1. Project Overview

### 1.1 Purpose

**RootLift** is a cross-platform Python CLI tool designed to securely download root-owned files from remote Linux servers via SSH. It solves the common DevOps challenge of fetching privileged files (logs, configs, backups) from production servers to Windows workstations or CI environments without interactive authentication.

### 1.2 Problem Statement

- Root-owned files on Linux servers cannot be read by regular SSH users
- Windows environments lack native tools for sudo-elevated remote file transfers
- Existing solutions (scp, rsync) require bash or manual intervention
- CI/CD pipelines need deterministic, non-interactive file fetching

### 1.3 Solution

A unified CLI tool that:

- Uses SSH key authentication with non-interactive sudo
- Automatically selects the optimal transfer backend per platform
- Provides structured output for automation integration
- Handles failures gracefully with retries and detailed diagnostics

### 1.4 Target Environments

| Environment | Role | Backend |
|-------------|------|---------|
| Windows 10/11 (no WSL) | Developer workstation | Paramiko + tar streaming |
| Linux (Ubuntu, RHEL, Alpine) | CI runners, containers | rsync with sudo |
| macOS | Developer workstation | rsync with sudo |

---

## 2. Use Cases

### UC-01: Nightly Log Collection

**Actor:** DevOps Engineer
**Scenario:** Automated nightly job pulls `/var/log/secure` from 50 servers
**Requirements:** Parallel execution, retry on failure, JSON summary for alerting

### UC-02: Incident Response

**Actor:** Security Analyst
**Scenario:** Manually fetch `/etc/shadow` from compromised server for audit
**Requirements:** Single-file mode, checksum verification, audit trail

### UC-03: Pre-Deployment Backup

**Actor:** CI Pipeline
**Scenario:** GitHub Actions workflow backs up `/etc/nginx/` before deploying new config
**Requirements:** Directory support, atomic operation, exit code compatibility

### UC-04: n8n Workflow Trigger

**Actor:** Automation Workflow
**Scenario:** n8n triggers file fetch after receiving alert webhook
**Requirements:** JSON output, webhook notification on completion, timeout handling

### UC-05: Configuration Drift Detection

**Actor:** Compliance System
**Scenario:** Daily comparison of `/etc/ssh/sshd_config` across fleet
**Requirements:** Checksum output, consistent file naming, batch host processing

---

## 3. Architecture

### 3.1 High-Level Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              CLIENT MACHINE                                  │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                         RootLift CLI                                 │   │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────────┐    │   │
│  │  │  Config  │  │   CLI    │  │   Job    │  │    Backend       │    │   │
│  │  │  Loader  │──│  Parser  │──│ Scheduler│──│    Selector      │    │   │
│  │  └──────────┘  └──────────┘  └──────────┘  └────────┬─────────┘    │   │
│  │                                                      │              │   │
│  │                              ┌───────────────────────┴────────┐     │   │
│  │                              ▼                                ▼     │   │
│  │                    ┌─────────────────┐            ┌───────────────┐ │   │
│  │                    │ Paramiko Backend│            │ Rsync Backend │ │   │
│  │                    │ (Windows/fallbk)│            │ (Linux/macOS) │ │   │
│  │                    └────────┬────────┘            └───────┬───────┘ │   │
│  │                             │                             │         │   │
│  │  ┌──────────┐  ┌───────────┴─────────────────────────────┴───────┐ │   │
│  │  │  Logger  │◄─│                 Transfer Engine                  │ │   │
│  │  └──────────┘  └─────────────────────────────────────────────────┘ │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                      │ SSH (port 22)                        │
└──────────────────────────────────────┼──────────────────────────────────────┘
                                       │
                                       ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                           REMOTE LINUX SERVER                                │
│  ┌────────────────────────────────────────────────────────────────────────┐ │
│  │                           SSH Daemon (sshd)                             │ │
│  │                                  │                                      │ │
│  │                    ┌─────────────┴─────────────┐                        │ │
│  │                    ▼                           ▼                        │ │
│  │         ┌─────────────────────┐    ┌─────────────────────┐              │ │
│  │         │  sudo tar (stream)  │    │    sudo rsync       │              │ │
│  │         │  for Paramiko       │    │    (daemon mode)    │              │ │
│  │         └──────────┬──────────┘    └──────────┬──────────┘              │ │
│  │                    │                          │                         │ │
│  │                    └──────────┬───────────────┘                         │ │
│  │                               ▼                                         │ │
│  │                    ┌─────────────────────┐                              │ │
│  │                    │   Root-owned Files  │                              │ │
│  │                    │  /var/log/secure    │                              │ │
│  │                    │  /etc/shadow        │                              │ │
│  │                    │  /root/*            │                              │ │
│  │                    └─────────────────────┘                              │ │
│  └────────────────────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 3.2 Component Interaction Diagram

```
┌─────────┐     ┌─────────┐     ┌───────────┐     ┌─────────┐     ┌──────────┐
│  User   │────▶│   CLI   │────▶│  Config   │────▶│   Job   │────▶│ Backend  │
│         │     │ Parser  │     │  Merger   │     │ Runner  │     │ Executor │
└─────────┘     └─────────┘     └───────────┘     └─────────┘     └──────────┘
                                                        │               │
                                                        ▼               ▼
                                                  ┌──────────┐   ┌───────────┐
                                                  │  Retry   │   │ Checksum  │
                                                  │  Handler │   │ Validator │
                                                  └──────────┘   └───────────┘
                                                        │               │
                                                        └───────┬───────┘
                                                                ▼
                                                         ┌────────────┐
                                                         │   Output   │
                                                         │  Reporter  │
                                                         └────────────┘
```

---

## 4. Component Breakdown

### 4.1 CLI Parser

**Responsibility:** Parse command-line arguments and validate input

**Behavior:**
- Uses `argparse` with subcommands
- Validates mutually exclusive options
- Provides `--help` with examples
- Supports shell completion generation

### 4.2 Config Loader

**Responsibility:** Load and validate YAML configuration files

**Behavior:**
- Loads from default paths (`~/.rootlift.yaml`, `./rootlift.yaml`)
- Supports explicit `--config` path
- Validates schema using JSON Schema
- Expands environment variables (`${VAR}` syntax)

### 4.3 Config Merger

**Responsibility:** Merge CLI arguments with config file values

**Priority (highest to lowest):**
1. CLI arguments
2. Environment variables (`ROOTLIFT_*`)
3. Config file values
4. Built-in defaults

### 4.4 Job Scheduler

**Responsibility:** Orchestrate multiple download jobs

**Behavior:**
- Builds job queue from config and CLI
- Manages parallel execution pool
- Tracks job status and results
- Enforces global timeout

### 4.5 Backend Selector

**Responsibility:** Choose optimal transfer backend

**Decision Matrix:**

| Condition | Selected Backend |
|-----------|------------------|
| OS = Windows | Paramiko |
| OS = Linux/macOS AND rsync available | Rsync |
| OS = Linux/macOS AND rsync unavailable | Paramiko (fallback) |
| `--backend=paramiko` forced | Paramiko |
| `--backend=rsync` forced | Rsync (error if unavailable) |

### 4.6 Paramiko Backend

**Responsibility:** Transfer files via SSH + tar streaming

**Capabilities:**
- Single file download
- Directory download (tar archive, auto-extracted)
- Preserves permissions and timestamps
- Bandwidth limiting via read throttling

**Limitations:**
- No partial resume
- Higher memory usage for large files
- Slower than rsync for large directories

### 4.7 Rsync Backend

**Responsibility:** Transfer files via rsync over SSH

**Capabilities:**
- Partial transfer resume
- Delta sync (only changed bytes)
- Native bandwidth limiting
- Preserves all file attributes

**Limitations:**
- Requires rsync on both client and server
- Not available on Windows without additional tools

### 4.8 Checksum Validator

**Responsibility:** Verify file integrity post-transfer

**Behavior:**
- Computes checksum on remote (via SSH command)
- Computes checksum on local after transfer
- Compares and reports mismatch
- Supports MD5, SHA256, SHA512

### 4.9 Retry Handler

**Responsibility:** Implement retry logic with backoff

**Behavior:**
- Exponential backoff with jitter
- Configurable max attempts
- Distinguishes retryable vs fatal errors
- Logs each retry attempt

### 4.10 Logger

**Responsibility:** Provide structured logging

**Outputs:**
- Console (human-readable or JSON)
- File (rotating, JSON lines)
- Syslog (optional)

### 4.11 Output Reporter

**Responsibility:** Generate final execution report

**Formats:**
- Human-readable summary
- JSON report (for automation)
- Exit code (for CI)

---

## 5. Data Flow

### 5.1 Single File Download (Paramiko)

```
┌────────┐    ┌────────────┐    ┌──────────────┐    ┌─────────────┐
│ Client │    │ SSH Session│    │ Remote Shell │    │ Remote File │
└───┬────┘    └─────┬──────┘    └──────┬───────┘    └──────┬──────┘
    │               │                   │                   │
    │  Connect      │                   │                   │
    │──────────────▶│                   │                   │
    │               │                   │                   │
    │  Authenticate │                   │                   │
    │──────────────▶│                   │                   │
    │               │                   │                   │
    │  Exec: sudo cat /path/to/file     │                   │
    │──────────────▶│──────────────────▶│                   │
    │               │                   │                   │
    │               │                   │  Read file        │
    │               │                   │──────────────────▶│
    │               │                   │                   │
    │               │                   │◀─────────────────-│
    │               │                   │  File content     │
    │               │◀──────────────────│                   │
    │◀──────────────│  Stream stdout    │                   │
    │               │                   │                   │
    │  Write to     │                   │                   │
    │  local file   │                   │                   │
    │               │                   │                   │
    │  Exec: sudo sha256sum /path/to/file                   │
    │──────────────▶│──────────────────▶│──────────────────▶│
    │               │                   │                   │
    │◀──────────────│◀──────────────────│  Checksum         │
    │               │                   │                   │
    │  Verify       │                   │                   │
    │  checksum     │                   │                   │
    │               │                   │                   │
    │  Close        │                   │                   │
    │──────────────▶│                   │                   │
    ▼               ▼                   ▼                   ▼
```

### 5.2 Directory Download (Paramiko + tar)

```
Client                          Remote Server
  │                                   │
  │  ssh: sudo tar -czf - /path/dir   │
  │──────────────────────────────────▶│
  │                                   │
  │◀──────────────────────────────────│
  │     [tar.gz stream via stdout]    │
  │                                   │
  │  Write to temp.tar.gz             │
  │                                   │
  │  Extract temp.tar.gz              │
  │  to local-path/                   │
  │                                   │
  │  Delete temp.tar.gz               │
  │                                   │
  ▼                                   ▼
```

### 5.3 Transfer via Rsync

```
Client                          Remote Server
  │                                   │
  │  rsync -avz --progress            │
  │  --rsync-path="sudo rsync"        │
  │  -e "ssh -i key"                  │
  │  user@host:/path  ./local         │
  │──────────────────────────────────▶│
  │                                   │
  │◀─────────────────────────────────▶│
  │     [rsync protocol delta sync]   │
  │                                   │
  │  Transfer complete                │
  │                                   │
  ▼                                   ▼
```

---

## 6. Security Model

### 6.1 Authentication Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                    Authentication Chain                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  1. SSH Key Loading                                              │
│     ┌─────────────┐                                              │
│     │ Private Key │◀── From: --key, ROOTLIFT_SSH_KEY,           │
│     │   (.pem)    │         ~/.ssh/id_rsa, ssh-agent             │
│     └──────┬──────┘                                              │
│            │                                                     │
│  2. Host Key Verification                                        │
│     ┌──────▼──────┐                                              │
│     │ Known Hosts │◀── From: ~/.ssh/known_hosts                  │
│     │   Check     │    Mode: strict (default), warn, disable     │
│     └──────┬──────┘                                              │
│            │                                                     │
│  3. SSH Connection                                               │
│     ┌──────▼──────┐                                              │
│     │   SSH       │    Key-based only, no password fallback      │
│     │ Handshake   │    Timeout: --connect-timeout (default 30s)  │
│     └──────┬──────┘                                              │
│            │                                                     │
│  4. Sudo Elevation                                               │
│     ┌──────▼──────┐                                              │
│     │   NOPASSWD  │    Requires sudoers configuration            │
│     │    Sudo     │    No TTY allocation (non-interactive)       │
│     └─────────────┘                                              │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 6.2 Host Key Verification Modes

| Mode | Behavior | Use Case |
|------|----------|----------|
| `strict` (default) | Reject unknown hosts, fail on mismatch | Production |
| `warn` | Log warning but continue | Development |
| `disable` | Skip verification entirely | **Not recommended** |

### 6.3 Credential Sources (Priority Order)

| Source | Example | Security Level |
|--------|---------|----------------|
| CLI argument | `--key /path/to/key` | Low (visible in process list) |
| Environment variable | `ROOTLIFT_SSH_KEY=/path` | Medium |
| Config file | `ssh_key: /path/to/key` | Medium (file permissions) |
| SSH agent | Auto-detected | High |
| Default path | `~/.ssh/id_rsa` | Medium |

### 6.4 Sudoers Configuration

**Minimal NOPASSWD configuration for RootLift:**

```sudoers
# /etc/sudoers.d/rootlift
# Allow 'deploy' user to run specific commands without password

# For Paramiko backend (tar streaming)
deploy ALL=(root) NOPASSWD: /bin/cat /var/log/*
deploy ALL=(root) NOPASSWD: /bin/tar -czf - /var/log/*
deploy ALL=(root) NOPASSWD: /usr/bin/sha256sum /var/log/*

# For rsync backend
deploy ALL=(root) NOPASSWD: /usr/bin/rsync --server --sender *

# More restrictive: specific paths only
deploy ALL=(root) NOPASSWD: /bin/cat /var/log/secure
deploy ALL=(root) NOPASSWD: /bin/cat /var/log/messages
deploy ALL=(root) NOPASSWD: /bin/cat /etc/nginx/nginx.conf
```

**Security-hardened sudoers with command validation:**

```sudoers
# /etc/sudoers.d/rootlift-hardened

# Define command aliases for allowed operations
Cmnd_Alias ROOTLIFT_READ = /bin/cat /var/log/*, \
                            /bin/cat /etc/nginx/*, \
                            /bin/cat /etc/ssh/sshd_config

Cmnd_Alias ROOTLIFT_TAR = /bin/tar -czf - /var/log/*, \
                           /bin/tar -czf - /etc/nginx/*

Cmnd_Alias ROOTLIFT_CHECKSUM = /usr/bin/sha256sum /var/log/*, \
                                /usr/bin/sha256sum /etc/nginx/*

Cmnd_Alias ROOTLIFT_RSYNC = /usr/bin/rsync --server --sender -logDtprze.iLsfxCIvu . /var/log/*, \
                             /usr/bin/rsync --server --sender -logDtprze.iLsfxCIvu . /etc/nginx/*

# Grant permissions
deploy ALL=(root) NOPASSWD: ROOTLIFT_READ, ROOTLIFT_TAR, ROOTLIFT_CHECKSUM, ROOTLIFT_RSYNC

# Deny dangerous commands explicitly
deploy ALL=(root) !ALL
```

### 6.5 SSH Key Best Practices

```
┌─────────────────────────────────────────────────────────────────┐
│                  SSH Key Security Checklist                      │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Key Generation:                                                 │
│  ✓ Use Ed25519 (preferred) or RSA 4096-bit                      │
│  ✓ Generate dedicated key for RootLift (not personal key)       │
│  ✓ Use passphrase + ssh-agent in interactive mode               │
│  ✓ No passphrase for CI (store securely in secrets manager)     │
│                                                                  │
│  Key Storage:                                                    │
│  ✓ Permissions: 600 (owner read/write only)                     │
│  ✓ Store in secrets manager (Vault, AWS Secrets, etc.)          │
│  ✓ Never commit to version control                              │
│  ✓ Rotate keys periodically (90 days recommended)               │
│                                                                  │
│  Key Deployment:                                                 │
│  ✓ Use `from=` restriction in authorized_keys                   │
│  ✓ Use `command=` restriction for maximum security              │
│  ✓ Limit to specific source IPs where possible                  │
│                                                                  │
│  Example authorized_keys entry:                                  │
│  from="10.0.0.0/8",command="/usr/local/bin/rootlift-wrapper"    │
│  ssh-ed25519 AAAA... rootlift@company                           │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 6.6 Threat Model

| Threat | Mitigation |
|--------|------------|
| MITM attack | Strict host key verification |
| Credential theft | SSH agent, no password auth |
| Privilege escalation | Whitelisted sudo commands |
| Data exfiltration | Audit logging, path restrictions |
| Replay attack | SSH protocol nonce |
| Key compromise | Key rotation, source IP restriction |

---

## 7. CLI Specification

### 7.1 Command Structure

```
rootlift [global-options] <command> [command-options]

Commands:
  fetch       Download files from remote host(s)
  test        Test connectivity and permissions
  version     Show version information
  config      Manage configuration
```

### 7.2 Global Options

| Option | Short | Type | Default | Description |
|--------|-------|------|---------|-------------|
| `--config` | `-c` | path | auto | Path to config file |
| `--log-level` | `-l` | enum | `info` | Logging level: debug, info, warn, error |
| `--log-format` | | enum | `text` | Output format: text, json |
| `--log-file` | | path | none | Write logs to file |
| `--quiet` | `-q` | flag | false | Suppress non-error output |
| `--no-color` | | flag | false | Disable colored output |

### 7.3 Fetch Command Options

| Option | Short | Type | Default | Description |
|--------|-------|------|---------|-------------|
| `--host` | `-H` | string | required | Remote hostname or IP |
| `--port` | `-P` | int | 22 | SSH port |
| `--user` | `-u` | string | current user | SSH username |
| `--key` | `-i` | path | auto | Path to SSH private key |
| `--remote-path` | `-r` | string | required | Remote file/directory path |
| `--local-path` | `-o` | path | `./<filename>` | Local destination path |
| `--backend` | `-b` | enum | auto | Force backend: auto, paramiko, rsync |
| `--checksum` | | enum | none | Verify checksum: none, md5, sha256, sha512 |
| `--dry-run` | `-n` | flag | false | Show what would be transferred |
| `--timeout` | `-t` | int | 300 | Transfer timeout in seconds |
| `--connect-timeout` | | int | 30 | Connection timeout in seconds |
| `--retries` | | int | 3 | Maximum retry attempts |
| `--retry-delay` | | int | 5 | Initial retry delay in seconds |
| `--bandwidth-limit` | | int | 0 | Bandwidth limit in KB/s (0=unlimited) |
| `--preserve` | | flag | true | Preserve file permissions/timestamps |
| `--host-key-check` | | enum | strict | Host key verification: strict, warn, disable |

### 7.4 Parallel Execution Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--parallel-hosts` | int | 1 | Number of hosts to process simultaneously |
| `--parallel-files` | int | 1 | Number of files per host simultaneously |
| `--max-connections` | int | 10 | Maximum total concurrent connections |

### 7.5 Notification Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--on-success` | url | none | Webhook URL to call on success |
| `--on-error` | url | none | Webhook URL to call on error |
| `--on-complete` | url | none | Webhook URL to call on completion (any status) |
| `--webhook-timeout` | int | 10 | Webhook request timeout in seconds |

### 7.6 Test Command Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--host` | string | required | Remote hostname to test |
| `--user` | string | current user | SSH username |
| `--key` | path | auto | Path to SSH private key |
| `--check-sudo` | flag | true | Verify sudo access |
| `--check-paths` | list | none | Verify read access to specific paths |

### 7.7 Exit Codes

| Code | Meaning | CI Interpretation |
|------|---------|-------------------|
| 0 | Success | Pass |
| 1 | General error | Fail |
| 2 | Connection failed | Fail (retryable) |
| 3 | Authentication failed | Fail (config issue) |
| 4 | Permission denied (sudo) | Fail (config issue) |
| 5 | Remote file not found | Fail |
| 6 | Checksum mismatch | Fail (retry recommended) |
| 7 | Timeout exceeded | Fail (retryable) |
| 8 | Partial failure (batch mode) | Unstable |
| 130 | Interrupted (Ctrl+C) | Aborted |

### 7.8 Usage Examples

```bash
# Basic single file download
rootlift fetch --host server1.example.com --user deploy \
  --remote-path /var/log/secure --local-path ./logs/secure.log

# Download with checksum verification
rootlift fetch -H server1 -u deploy -r /etc/shadow -o ./shadow \
  --checksum sha256

# Dry run to preview transfer
rootlift fetch -H server1 -u deploy -r /var/log/ -o ./logs/ --dry-run

# Parallel download from multiple hosts (via config)
rootlift fetch --config batch-job.yaml --parallel-hosts 5

# Force specific backend
rootlift fetch -H server1 -u deploy -r /var/log/messages \
  --backend paramiko

# With bandwidth limiting
rootlift fetch -H server1 -u deploy -r /var/log/large.log \
  --bandwidth-limit 1024

# Test connectivity before batch job
rootlift test --host server1 --user deploy --check-sudo \
  --check-paths /var/log/secure,/etc/nginx/

# JSON output for automation
rootlift fetch -H server1 -u deploy -r /var/log/secure \
  --log-format json --quiet
```

---

## 8. Configuration File

### 8.1 Configuration Overview

RootLift uses YAML configuration files to define download jobs. The configuration supports two fundamental path types:

| Path Type | Description | Use Case |
|-----------|-------------|----------|
| **Static** | Fixed paths that never change | Config files, known log locations |
| **Dynamic** | Paths resolved at runtime using selectors | Latest backup folder, newest log file |

```
┌─────────────────────────────────────────────────────────────────┐
│                  Configuration File Structure                    │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  rootlift.yaml                                                   │
│  │                                                               │
│  ├── version: "1"              # Schema version                  │
│  │                                                               │
│  ├── defaults:                 # Global defaults                 │
│  │   └── (connection settings, timeouts, etc.)                  │
│  │                                                               │
│  ├── hosts:                    # Host definitions                │
│  │   └── (named host configurations)                            │
│  │                                                               │
│  ├── paths:                    # Path definitions                │
│  │   ├── static:               # Fixed paths                     │
│  │   │   └── (always same location)                             │
│  │   └── dynamic:              # Runtime-resolved paths          │
│  │       └── (selectors: latest, oldest, pattern)               │
│  │                                                               │
│  ├── jobs:                     # Download jobs                   │
│  │   └── (combine hosts + paths)                                │
│  │                                                               │
│  └── notifications:            # Webhooks                        │
│      └── (on_success, on_error, on_complete)                    │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 8.2 Configuration File Locations

RootLift searches for configuration files in the following order:

1. `--config` CLI argument (explicit path)
2. `ROOTLIFT_CONFIG` environment variable
3. `./rootlift.yaml` (current directory)
4. `./rootlift.yml` (current directory)
5. `~/.config/rootlift/config.yaml` (user config)
6. `~/.rootlift.yaml` (user home)
7. `/etc/rootlift/config.yaml` (system-wide, Linux only)

### 8.3 Complete Configuration Schema

```yaml
# rootlift.yaml — Complete Configuration Example
# ================================================

# Schema version (required)
# Allows future schema migrations
version: "1"

# ============================================================
# DEFAULTS SECTION
# Global settings inherited by all hosts and jobs
# ============================================================
defaults:
  # SSH Connection
  user: deploy                      # SSH username
  port: 22                          # SSH port
  key: ~/.ssh/rootlift_ed25519      # Path to private key

  # Timeouts (seconds)
  connect_timeout: 30               # SSH connection timeout
  command_timeout: 60               # Remote command timeout
  transfer_timeout: 300             # File transfer timeout

  # Retry settings
  retries: 3                        # Max retry attempts
  retry_delay: 5                    # Initial delay (seconds)
  retry_backoff: exponential        # none | linear | exponential
  retry_max_delay: 300              # Max delay between retries

  # Transfer settings
  bandwidth_limit: 0                # KB/s, 0 = unlimited
  checksum: sha256                  # none | md5 | sha256 | sha512
  preserve: true                    # Preserve permissions/timestamps

  # Security
  host_key_check: strict            # strict | warn | disable

  # Backend
  backend: auto                     # auto | paramiko | rsync

  # Logging
  log_level: info                   # debug | info | warn | error
  log_format: text                  # text | json

# ============================================================
# HOSTS SECTION
# Define remote servers with their connection settings
# ============================================================
hosts:
  # Simple host definition
  webserver1:
    address: 192.168.1.10
    # Inherits user, port, key from defaults

  # Host with custom settings
  webserver2:
    address: 192.168.1.11
    user: webadmin                  # Override default user
    key: ~/.ssh/web2_key            # Different SSH key

  # Host with full customization
  dbserver:
    address: db.internal.example.com
    user: dbadmin
    port: 2222
    key: ~/.ssh/db_key
    connect_timeout: 60             # Longer timeout for this host

  # Host with environment variable
  production:
    address: ${PROD_SERVER_IP}
    user: ${PROD_USER:-deploy}
    key: ${PROD_SSH_KEY}

# ============================================================
# PATHS SECTION
# Define what to download (static and dynamic paths)
# ============================================================
paths:
  # --------------------------------------------------------
  # STATIC PATHS
  # Fixed locations that never change
  # --------------------------------------------------------
  static:
    # Single file
    secure-log:
      type: file
      remote: /var/log/secure
      description: "Security/authentication log"

    # Single file with custom local name
    shadow-file:
      type: file
      remote: /etc/shadow
      local_name: "shadow_{host}_{date}.txt"  # Template supported

    # Directory (recursive)
    nginx-config:
      type: directory
      remote: /etc/nginx/
      description: "Nginx configuration directory"

    # Directory with exclusions
    app-logs:
      type: directory
      remote: /var/log/myapp/
      exclude:
        - "*.tmp"
        - "*.pid"
        - "debug/*"

    # Multiple related files
    postgres-configs:
      type: bundle
      files:
        - /etc/postgresql/14/main/postgresql.conf
        - /etc/postgresql/14/main/pg_hba.conf
        - /etc/postgresql/14/main/pg_ident.conf
      description: "PostgreSQL configuration files"

  # --------------------------------------------------------
  # DYNAMIC PATHS
  # Resolved at runtime using selectors
  # --------------------------------------------------------
  dynamic:
    # ======================================
    # SELECTOR: latest
    # Get the most recently modified item
    # ======================================

    # Latest file by modification time
    latest-app-log:
      type: file
      base_path: /var/log/myapp/
      selector: latest
      pattern: "app-*.log"          # Glob pattern to match
      description: "Most recent application log file"

    # Latest directory by modification time
    latest-backup:
      type: directory
      base_path: /backups/daily/
      selector: latest
      pattern: "*"                  # Any directory
      description: "Most recent daily backup folder"

    # Latest with date-based naming
    latest-mysql-backup:
      type: file
      base_path: /backups/mysql/
      selector: latest
      pattern: "dump-*.sql.gz"
      description: "Latest MySQL dump file"

    # ======================================
    # SELECTOR: oldest
    # Get the least recently modified item
    # ======================================

    oldest-archive:
      type: file
      base_path: /archives/
      selector: oldest
      pattern: "archive-*.tar.gz"
      description: "Oldest archive (for rotation check)"

    # ======================================
    # SELECTOR: newest_by_name
    # Sort by name (alphanumeric), take last
    # Useful for date-stamped folders: 2024-01-15/
    # ======================================

    latest-dated-backup:
      type: directory
      base_path: /backups/
      selector: newest_by_name
      pattern: "????-??-??"         # Matches YYYY-MM-DD folders
      description: "Backup folder with latest date in name"

    # ======================================
    # SELECTOR: oldest_by_name
    # Sort by name (alphanumeric), take first
    # ======================================

    oldest-dated-log:
      type: file
      base_path: /var/log/archived/
      selector: oldest_by_name
      pattern: "syslog-*.gz"
      description: "Oldest archived syslog"

    # ======================================
    # SELECTOR: largest
    # Get the largest file by size
    # ======================================

    largest-log:
      type: file
      base_path: /var/log/
      selector: largest
      pattern: "*.log"
      description: "Largest log file (for investigation)"

    # ======================================
    # SELECTOR: smallest
    # Get the smallest file by size
    # ======================================

    smallest-backup:
      type: file
      base_path: /backups/
      selector: smallest
      pattern: "*.tar.gz"
      description: "Smallest backup (sanity check)"

    # ======================================
    # SELECTOR: nth
    # Get the Nth item after sorting
    # ======================================

    second-latest-backup:
      type: directory
      base_path: /backups/daily/
      selector: nth
      sort_by: mtime               # mtime | name | size
      sort_order: desc             # asc | desc
      index: 1                     # 0-based, so 1 = second item
      pattern: "*"
      description: "Second most recent backup"

    # ======================================
    # SELECTOR: all_matching
    # Get all items matching pattern (batch)
    # ======================================

    all-error-logs:
      type: file
      base_path: /var/log/
      selector: all_matching
      pattern: "*error*.log"
      limit: 10                    # Max files to fetch
      description: "All error logs (up to 10)"

    # ======================================
    # SELECTOR: today / yesterday / days_ago
    # Date-based selection
    # ======================================

    todays-log:
      type: file
      base_path: /var/log/myapp/
      selector: today
      pattern: "app-{date}.log"    # {date} = YYYY-MM-DD
      description: "Today's application log"

    yesterdays-backup:
      type: directory
      base_path: /backups/daily/
      selector: yesterday
      pattern: "{date}"            # Folder named YYYY-MM-DD
      description: "Yesterday's backup"

    week-old-logs:
      type: file
      base_path: /var/log/archived/
      selector: days_ago
      days: 7
      pattern: "syslog-{date}.gz"
      description: "Logs from 7 days ago"

# ============================================================
# JOBS SECTION
# Combine hosts and paths into executable download jobs
# ============================================================
jobs:
  # --------------------------------------------------------
  # Simple job: one host, one static path
  # --------------------------------------------------------
  fetch-nginx-config:
    description: "Backup nginx configuration"
    host: webserver1
    path: nginx-config             # Reference to paths.static.nginx-config
    local_path: ./backups/{host}/nginx/

  # --------------------------------------------------------
  # Job with static path, multiple hosts
  # --------------------------------------------------------
  collect-secure-logs:
    description: "Collect security logs from all servers"
    hosts:
      - webserver1
      - webserver2
      - dbserver
    path: secure-log
    local_path: ./logs/{host}/secure.log
    parallel_hosts: 3

  # --------------------------------------------------------
  # Job with dynamic path
  # --------------------------------------------------------
  fetch-latest-backup:
    description: "Get most recent backup from DB server"
    host: dbserver
    path: latest-backup            # Reference to paths.dynamic.latest-backup
    local_path: ./backups/db-latest/
    checksum: sha256

  # --------------------------------------------------------
  # Job with dynamic path, multiple hosts
  # --------------------------------------------------------
  collect-latest-logs:
    description: "Get latest app log from each server"
    hosts:
      - webserver1
      - webserver2
    path: latest-app-log
    local_path: ./logs/{host}/app-latest.log

  # --------------------------------------------------------
  # Job with inline path definition (no reference)
  # --------------------------------------------------------
  adhoc-fetch:
    description: "One-off fetch without predefined path"
    host: webserver1
    inline_path:
      type: file
      remote: /tmp/debug-output.txt
    local_path: ./debug/

  # --------------------------------------------------------
  # Job with inline dynamic path
  # --------------------------------------------------------
  adhoc-latest:
    description: "Fetch latest file from custom location"
    host: production
    inline_path:
      type: file
      base_path: /var/log/custom/
      selector: latest
      pattern: "*.log"
    local_path: ./custom-logs/

  # --------------------------------------------------------
  # Job with multiple paths (batch)
  # --------------------------------------------------------
  full-config-backup:
    description: "Complete configuration backup"
    host: webserver1
    paths:                         # Multiple path references
      - nginx-config
      - postgres-configs
      - secure-log
    local_path: ./full-backup/{host}/{path_name}/

  # --------------------------------------------------------
  # Job with conditional execution
  # --------------------------------------------------------
  conditional-fetch:
    description: "Only fetch if file exists and is recent"
    host: dbserver
    path: latest-backup
    local_path: ./backups/
    conditions:
      min_size: 1MB                # Skip if smaller
      max_age: 24h                 # Skip if older than 24 hours
      must_exist: true             # Fail if not found (default: true)

  # --------------------------------------------------------
  # Complex job with all options
  # --------------------------------------------------------
  production-backup:
    description: "Production database backup retrieval"
    host: production
    path: latest-mysql-backup
    local_path: ./prod-backups/{date}/

    # Overrides
    timeout: 600
    retries: 5
    bandwidth_limit: 5120          # 5 MB/s limit

    # Validation
    checksum: sha512
    min_size: 100MB                # Sanity check

    # Post-actions
    on_success:
      - log: "Backup fetched successfully"
      - webhook: ${SLACK_WEBHOOK}
    on_error:
      - webhook: ${PAGERDUTY_WEBHOOK}
      - log_level: error

# ============================================================
# PROFILES SECTION
# Named groups of settings for different environments
# ============================================================
profiles:
  development:
    defaults:
      host_key_check: warn
      log_level: debug
    hosts:
      webserver1:
        address: 192.168.56.10     # Local VM

  staging:
    defaults:
      host_key_check: strict
      log_level: info
    hosts:
      webserver1:
        address: staging.example.com

  production:
    defaults:
      host_key_check: strict
      log_level: warn
      retries: 5
    hosts:
      webserver1:
        address: prod.example.com
        key: ${PROD_SSH_KEY}

# ============================================================
# NOTIFICATIONS SECTION
# Webhooks and alerts
# ============================================================
notifications:
  on_success:
    url: https://hooks.slack.com/services/XXX/YYY/ZZZ
    method: POST
    headers:
      Content-Type: application/json
    body: |
      {
        "text": "RootLift: Successfully fetched {files_count} files from {hosts_count} hosts",
        "attachments": [{
          "color": "good",
          "fields": [
            {"title": "Duration", "value": "{duration}", "short": true},
            {"title": "Total Size", "value": "{total_size}", "short": true}
          ]
        }]
      }

  on_error:
    url: ${PAGERDUTY_WEBHOOK}
    method: POST
    body: |
      {
        "routing_key": "${PAGERDUTY_KEY}",
        "event_action": "trigger",
        "payload": {
          "summary": "RootLift fetch failed: {error_message}",
          "severity": "error",
          "source": "rootlift"
        }
      }

  on_complete:
    url: https://metrics.example.com/webhook
    method: POST
    body: |
      {
        "job": "{job_name}",
        "status": "{status}",
        "duration_ms": {duration_ms},
        "files": {files_count},
        "bytes": {bytes_total}
      }
```

### 8.4 Dynamic Path Selectors Reference

#### Selector Types

| Selector | Sort Criteria | Returns | Description |
|----------|---------------|---------|-------------|
| `latest` | Modification time (desc) | First | Most recently modified |
| `oldest` | Modification time (asc) | First | Least recently modified |
| `newest_by_name` | Name alphanumeric (desc) | First | Last alphabetically |
| `oldest_by_name` | Name alphanumeric (asc) | First | First alphabetically |
| `largest` | File size (desc) | First | Biggest file |
| `smallest` | File size (asc) | First | Smallest file |
| `nth` | Configurable | Nth item | Specific position |
| `all_matching` | Configurable | All (limited) | Batch selection |
| `today` | Date match | Matching | Files from today |
| `yesterday` | Date match | Matching | Files from yesterday |
| `days_ago` | Date match | Matching | Files from N days ago |

#### Selector Behavior Flowchart

```
┌─────────────────┐
│  Dynamic Path   │
│   Definition    │
└────────┬────────┘
         │
         ▼
┌─────────────────┐     ┌─────────────────────────────────────┐
│  Connect to     │     │  Remote Command:                    │
│  Remote Host    │────▶│  find {base_path} -name "{pattern}" │
└────────┬────────┘     │       -maxdepth 1 -type {f|d}       │
         │              └─────────────────────────────────────┘
         ▼
┌─────────────────┐
│  Get Metadata   │     For each match:
│  for Matches    │────▶ - mtime (modification time)
└────────┬────────┘      - size (bytes)
         │               - name
         ▼
┌─────────────────┐
│ Apply Selector  │
│    Logic        │
└────────┬────────┘
         │
    ┌────┴────┬────────┬────────┬────────┐
    ▼         ▼        ▼        ▼        ▼
┌───────┐ ┌───────┐ ┌──────┐ ┌──────┐ ┌───────┐
│latest │ │oldest │ │ nth  │ │ all  │ │ date  │
│oldest │ │newest │ │      │ │match │ │ match │
│by_name│ │by_name│ │      │ │      │ │       │
└───┬───┘ └───┬───┘ └──┬───┘ └──┬───┘ └───┬───┘
    │         │        │        │         │
    └────┬────┴────────┴────────┴─────────┘
         │
         ▼
┌─────────────────┐
│ Resolved Path   │
│ (absolute)      │
└─────────────────┘
```

#### Remote Commands by Selector

| Selector | Remote Command |
|----------|----------------|
| `latest` | `sudo find {base} -maxdepth 1 -name "{pattern}" -exec stat -c '%Y %n' {} \; \| sort -rn \| head -1 \| cut -d' ' -f2-` |
| `oldest` | `sudo find {base} -maxdepth 1 -name "{pattern}" -exec stat -c '%Y %n' {} \; \| sort -n \| head -1 \| cut -d' ' -f2-` |
| `newest_by_name` | `sudo find {base} -maxdepth 1 -name "{pattern}" \| sort -r \| head -1` |
| `largest` | `sudo find {base} -maxdepth 1 -name "{pattern}" -exec stat -c '%s %n' {} \; \| sort -rn \| head -1 \| cut -d' ' -f2-` |
| `today` | `sudo find {base} -maxdepth 1 -name "{pattern}" -newermt "$(date +%Y-%m-%d)" ! -newermt "$(date -d tomorrow +%Y-%m-%d)"` |

### 8.5 Path Templates

Both `remote` and `local_path` support template variables:

| Variable | Description | Example Value |
|----------|-------------|---------------|
| `{host}` | Hostname from job | `webserver1` |
| `{address}` | Host IP/FQDN | `192.168.1.10` |
| `{date}` | Current date | `2026-01-16` |
| `{time}` | Current time | `14-30-45` |
| `{datetime}` | Date and time | `2026-01-16_14-30-45` |
| `{timestamp}` | Unix timestamp | `1737034245` |
| `{job_name}` | Job identifier | `fetch-nginx-config` |
| `{path_name}` | Path identifier | `nginx-config` |
| `{remote_name}` | Remote filename | `nginx.conf` |
| `{remote_dir}` | Remote directory | `/etc/nginx` |
| `{user}` | SSH username | `deploy` |
| `{profile}` | Active profile | `production` |
| `{env:VAR}` | Environment variable | Value of `$VAR` |

**Template Examples:**

```yaml
jobs:
  backup-with-timestamp:
    host: webserver1
    path: nginx-config
    # Results in: ./backups/webserver1/2026-01-16_14-30-45/nginx/
    local_path: ./backups/{host}/{datetime}/{path_name}/

  backup-with-env:
    host: production
    path: secure-log
    # Results in: ./prod-logs/myproject/secure.log (if PROJECT_NAME=myproject)
    local_path: ./prod-logs/{env:PROJECT_NAME}/secure.log
```

### 8.6 Environment Variable Expansion

Configuration values support multiple expansion syntaxes:

```yaml
# Direct substitution (fails if not set)
key: ${ROOTLIFT_SSH_KEY}

# With default value (uses default if not set)
user: ${DEPLOY_USER:-deploy}

# With error message (fails with custom message if not set)
address: ${PROD_IP:?Production IP must be set}

# Nested in strings
local_path: /data/${PROJECT}/${ENVIRONMENT}/backups/
```

### 8.7 Configuration Precedence

```
┌─────────────────────────────────────────────────────────────────┐
│                    Configuration Precedence                      │
│                    (Highest to Lowest)                           │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  1. CLI Arguments                                                │
│     └─▶ --host, --user, --timeout, etc.                         │
│                                                                  │
│  2. Environment Variables                                        │
│     └─▶ ROOTLIFT_HOST, ROOTLIFT_USER, ROOTLIFT_TIMEOUT          │
│                                                                  │
│  3. Job-specific settings                                        │
│     └─▶ jobs.my-job.timeout: 600                                │
│                                                                  │
│  4. Profile settings (if active)                                 │
│     └─▶ profiles.production.defaults.timeout: 300               │
│                                                                  │
│  5. Host-specific settings                                       │
│     └─▶ hosts.webserver1.timeout: 120                           │
│                                                                  │
│  6. Global defaults                                              │
│     └─▶ defaults.timeout: 300                                   │
│                                                                  │
│  7. Built-in defaults                                            │
│     └─▶ timeout: 300 (hardcoded)                                │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 8.8 Environment Variables Reference

| Variable | Overrides | Description |
|----------|-----------|-------------|
| `ROOTLIFT_CONFIG` | `--config` | Config file path |
| `ROOTLIFT_PROFILE` | `--profile` | Active profile name |
| `ROOTLIFT_HOST` | `--host` | Target host |
| `ROOTLIFT_USER` | `--user` | SSH username |
| `ROOTLIFT_SSH_KEY` | `--key` | SSH private key path |
| `ROOTLIFT_PORT` | `--port` | SSH port |
| `ROOTLIFT_TIMEOUT` | `--timeout` | Transfer timeout |
| `ROOTLIFT_LOG_LEVEL` | `--log-level` | Logging level |
| `ROOTLIFT_LOG_FORMAT` | `--log-format` | Output format |
| `ROOTLIFT_HOST_KEY_CHECK` | `--host-key-check` | Host key verification |
| `ROOTLIFT_BACKEND` | `--backend` | Force backend |
| `ROOTLIFT_DRY_RUN` | `--dry-run` | Enable dry-run mode |

### 8.9 Configuration Validation

RootLift validates configuration on load:

```
┌─────────────────────────────────────────────────────────────────┐
│                    Validation Pipeline                           │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  1. YAML Syntax Check                                            │
│     └─▶ Parse YAML, fail on syntax errors                       │
│                                                                  │
│  2. Schema Validation                                            │
│     └─▶ Validate against JSON Schema                            │
│     └─▶ Check required fields                                   │
│     └─▶ Validate enum values                                    │
│                                                                  │
│  3. Reference Resolution                                         │
│     └─▶ Verify all path references exist                        │
│     └─▶ Verify all host references exist                        │
│                                                                  │
│  4. Environment Variable Expansion                               │
│     └─▶ Expand ${VAR} syntax                                    │
│     └─▶ Fail on required but missing variables                  │
│                                                                  │
│  5. Semantic Validation                                          │
│     └─▶ Check path patterns are valid globs                     │
│     └─▶ Verify selector combinations are valid                  │
│     └─▶ Check for circular references                           │
│                                                                  │
│  6. Warning Generation                                           │
│     └─▶ Unused host definitions                                 │
│     └─▶ Unused path definitions                                 │
│     └─▶ Deprecated options                                      │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 8.10 Real-World Configuration Examples

#### Example 1: Daily Log Collection

```yaml
# daily-logs.yaml
# Collects various logs from multiple servers nightly

version: "1"

defaults:
  user: logcollector
  key: ~/.ssh/logcollector_key
  checksum: sha256
  log_level: info

hosts:
  web1:
    address: 10.0.1.10
  web2:
    address: 10.0.1.11
  api1:
    address: 10.0.2.10
  db1:
    address: 10.0.3.10

paths:
  static:
    nginx-access:
      type: file
      remote: /var/log/nginx/access.log
    nginx-error:
      type: file
      remote: /var/log/nginx/error.log
    syslog:
      type: file
      remote: /var/log/syslog

  dynamic:
    app-latest:
      type: file
      base_path: /var/log/myapp/
      selector: latest
      pattern: "app-*.log"

jobs:
  web-logs:
    hosts: [web1, web2]
    paths: [nginx-access, nginx-error, app-latest]
    local_path: ./logs/{date}/{host}/
    parallel_hosts: 2

  system-logs:
    hosts: [web1, web2, api1, db1]
    path: syslog
    local_path: ./logs/{date}/{host}/syslog.log
    parallel_hosts: 4

notifications:
  on_error:
    url: ${SLACK_WEBHOOK}
```

#### Example 2: Backup Retrieval

```yaml
# backup-fetch.yaml
# Fetches latest backups from database servers

version: "1"

defaults:
  user: backup
  key: ${BACKUP_SSH_KEY}
  timeout: 1800  # 30 minutes for large backups
  bandwidth_limit: 10240  # 10 MB/s to not saturate network

hosts:
  mysql-primary:
    address: mysql-primary.internal
  mysql-replica:
    address: mysql-replica.internal
  postgres-primary:
    address: pg-primary.internal

paths:
  dynamic:
    latest-mysql-full:
      type: file
      base_path: /backups/mysql/full/
      selector: latest
      pattern: "full-*.sql.gz"

    latest-mysql-incremental:
      type: directory
      base_path: /backups/mysql/incremental/
      selector: latest
      pattern: "incr-*"

    latest-pg-dump:
      type: file
      base_path: /backups/postgresql/
      selector: latest
      pattern: "pg_dump-*.sql.gz"

    yesterdays-pg-dump:
      type: file
      base_path: /backups/postgresql/
      selector: yesterday
      pattern: "pg_dump-{date}.sql.gz"

jobs:
  mysql-full-backup:
    host: mysql-primary
    path: latest-mysql-full
    local_path: ./backups/mysql/{date}/
    checksum: sha512
    conditions:
      min_size: 500MB  # Full backup should be large
      max_age: 24h

  mysql-incremental:
    host: mysql-replica
    path: latest-mysql-incremental
    local_path: ./backups/mysql/incremental/{date}/

  postgres-backup:
    host: postgres-primary
    path: latest-pg-dump
    local_path: ./backups/postgres/{date}/
    checksum: sha512

notifications:
  on_complete:
    url: ${BACKUP_WEBHOOK}
    body: |
      {"backup_job": "{job_name}", "status": "{status}", "size": "{total_size}"}
```

#### Example 3: CI/CD Configuration Fetch

```yaml
# ci-config-fetch.yaml
# Used in CI pipelines to fetch configs before deployment

version: "1"

profiles:
  staging:
    defaults:
      host_key_check: strict
    hosts:
      target:
        address: staging.example.com

  production:
    defaults:
      host_key_check: strict
      retries: 5
    hosts:
      target:
        address: prod.example.com
        key: ${PROD_SSH_KEY}

defaults:
  user: deploy
  key: ${CI_SSH_KEY}
  timeout: 60
  log_format: json

paths:
  static:
    nginx-conf:
      type: directory
      remote: /etc/nginx/
      exclude: ["*.bak", "*.old"]

    app-config:
      type: file
      remote: /etc/myapp/config.yaml

    env-file:
      type: file
      remote: /etc/myapp/.env

jobs:
  pre-deploy-backup:
    description: "Backup current configs before deployment"
    host: target
    paths: [nginx-conf, app-config, env-file]
    local_path: ./backup-before-deploy/{datetime}/
    checksum: sha256
```

#### Example 4: Multi-Environment with Profiles

```yaml
# multi-env.yaml
# Same jobs, different environments

version: "1"

profiles:
  dev:
    hosts:
      app:
        address: 192.168.56.10
      db:
        address: 192.168.56.11
    defaults:
      host_key_check: warn
      log_level: debug

  staging:
    hosts:
      app:
        address: staging-app.internal
      db:
        address: staging-db.internal
    defaults:
      host_key_check: strict
      log_level: info

  prod:
    hosts:
      app:
        address: prod-app.internal
      db:
        address: prod-db.internal
    defaults:
      host_key_check: strict
      log_level: warn
      retries: 5
      key: ${PROD_KEY}

defaults:
  user: deploy
  key: ~/.ssh/deploy_key

paths:
  dynamic:
    latest-release:
      type: directory
      base_path: /var/www/releases/
      selector: latest
      pattern: "release-*"

jobs:
  fetch-current-release:
    host: app
    path: latest-release
    local_path: ./releases/{profile}/{datetime}/
```

**Usage with profiles:**

```bash
# Development environment
rootlift fetch --config multi-env.yaml --profile dev --job fetch-current-release

# Production environment
rootlift fetch --config multi-env.yaml --profile prod --job fetch-current-release
```

---

## 9. Credentials Management

### 9.1 Overview: Two-File Architecture

RootLift использует **разделение конфигурации и credentials** для безопасности:

```
┌─────────────────────────────────────────────────────────────────┐
│                    Two-File Architecture                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─────────────────────────┐    ┌─────────────────────────────┐ │
│  │    rootlift.yaml        │    │    credentials.yaml         │ │
│  │    (Main Config)        │    │    (Secrets)                │ │
│  ├─────────────────────────┤    ├─────────────────────────────┤ │
│  │                         │    │                             │ │
│  │  • Hosts definitions    │    │  • SSH private keys         │ │
│  │  • Paths to download    │    │  • Key passphrases          │ │
│  │  • Jobs configuration   │    │  • Vault tokens             │ │
│  │  • Credential NAMES     │◀──▶│  • Webhook secrets          │ │
│  │    (references)         │    │  • API tokens               │ │
│  │                         │    │                             │ │
│  ├─────────────────────────┤    ├─────────────────────────────┤ │
│  │  Permissions: 644       │    │  Permissions: 600           │ │
│  │  Can be in Git          │    │  NEVER in Git               │ │
│  │  Shareable              │    │  Machine-specific           │ │
│  └─────────────────────────┘    └─────────────────────────────┘ │
│                                                                  │
│  Benefits:                                                       │
│  ✓ Config can be version-controlled                             │
│  ✓ Secrets stay on local machine                                │
│  ✓ Different credentials per environment                        │
│  ✓ Easy secret rotation without config changes                  │
│  ✓ CI/CD can inject secrets at runtime                          │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 9.2 Credential Sources (Priority Order)

RootLift загружает credentials из нескольких источников с чётким приоритетом:

```
┌─────────────────────────────────────────────────────────────────┐
│              Credential Resolution Priority                      │
│              (Highest to Lowest)                                 │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  1. CLI Arguments (highest priority)                             │
│     └─▶ --key /path/to/key --key-passphrase "..."               │
│     └─▶ Useful for one-off overrides                            │
│                                                                  │
│  2. Environment Variables                                        │
│     └─▶ ROOTLIFT_CRED_<name>_KEY=/path/to/key                   │
│     └─▶ Best for CI/CD pipelines                                │
│                                                                  │
│  3. HashiCorp Vault                                              │
│     └─▶ vault://secret/rootlift/prod-servers                    │
│     └─▶ Enterprise secret management                            │
│                                                                  │
│  4. AWS Secrets Manager                                          │
│     └─▶ aws-sm://rootlift/credentials                           │
│     └─▶ Cloud-native secret management                          │
│                                                                  │
│  5. Credentials File (credentials.yaml)                          │
│     └─▶ Local file with restricted permissions                  │
│     └─▶ Development and local usage                             │
│                                                                  │
│  6. Inline in Config (lowest priority)                           │
│     └─▶ Direct paths in rootlift.yaml                           │
│     └─▶ Only for non-sensitive data (public keys)               │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 9.3 Credentials File Format

```yaml
# credentials.yaml
# SECURITY: This file must have permissions 600 (owner read/write only)
# NEVER commit this file to version control

# Schema version
version: "1"

# ============================================================
# CREDENTIALS SECTION
# Named credential sets that can be referenced from main config
# ============================================================
credentials:
  # --------------------------------------------------------
  # Simple credential: just SSH key path
  # --------------------------------------------------------
  dev-servers:
    ssh_key: ~/.ssh/dev_ed25519

  # --------------------------------------------------------
  # Credential with passphrase-protected key
  # --------------------------------------------------------
  staging-servers:
    ssh_key: ~/.ssh/staging_ed25519
    ssh_key_passphrase: "my-secure-passphrase"  # Or use ${ENV_VAR}

  # --------------------------------------------------------
  # Credential with inline private key (for CI/CD)
  # --------------------------------------------------------
  ci-deploy:
    ssh_key_content: |
      -----BEGIN OPENSSH PRIVATE KEY-----
      b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAMwAAAAtzc2gtZW
      QyNTUxOQAAACBHK2Ow9KEnCx5lxhCHGLqLImRDpfh7GKWK...
      -----END OPENSSH PRIVATE KEY-----
    # Note: Prefer file path over inline for security

  # --------------------------------------------------------
  # Credential with different user per host
  # --------------------------------------------------------
  production:
    ssh_key: /secure/keys/prod_rsa
    ssh_key_passphrase: ${PROD_KEY_PASSPHRASE}
    default_user: prodadmin

  # --------------------------------------------------------
  # Credential loaded from Vault
  # --------------------------------------------------------
  vault-managed:
    source: vault
    vault_path: secret/data/rootlift/prod
    vault_key_field: ssh_private_key
    vault_user_field: ssh_user

  # --------------------------------------------------------
  # Credential loaded from AWS Secrets Manager
  # --------------------------------------------------------
  aws-managed:
    source: aws-secrets-manager
    secret_id: rootlift/production-keys
    region: us-east-1
    key_field: ssh_key
    passphrase_field: ssh_passphrase

  # --------------------------------------------------------
  # Credential with host-specific overrides
  # --------------------------------------------------------
  multi-host:
    default:
      ssh_key: ~/.ssh/default_key
      user: deploy
    overrides:
      db-server:
        ssh_key: ~/.ssh/db_key
        user: dbadmin
      legacy-server:
        ssh_key: ~/.ssh/legacy_rsa
        user: root
        port: 2222

# ============================================================
# VAULT CONFIGURATION (if using HashiCorp Vault)
# ============================================================
vault:
  address: https://vault.example.com:8200
  auth_method: token              # token | approle | kubernetes
  token: ${VAULT_TOKEN}           # For token auth
  # For AppRole auth:
  # role_id: ${VAULT_ROLE_ID}
  # secret_id: ${VAULT_SECRET_ID}
  namespace: ""                   # Vault Enterprise namespace
  timeout: 30
  tls_verify: true

# ============================================================
# AWS CONFIGURATION (if using AWS Secrets Manager)
# ============================================================
aws:
  region: ${AWS_REGION:-us-east-1}
  # Credentials from:
  # 1. Environment: AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY
  # 2. IAM Role (EC2, ECS, Lambda)
  # 3. Explicit (not recommended):
  # access_key_id: ${AWS_ACCESS_KEY_ID}
  # secret_access_key: ${AWS_SECRET_ACCESS_KEY}

# ============================================================
# WEBHOOK SECRETS
# ============================================================
webhooks:
  slack:
    url: https://hooks.slack.com/services/XXX/YYY/ZZZ
    # No auth header needed for Slack webhooks

  pagerduty:
    url: https://events.pagerduty.com/v2/enqueue
    routing_key: ${PAGERDUTY_ROUTING_KEY}

  custom-api:
    url: https://api.example.com/hooks/rootlift
    headers:
      Authorization: "Bearer ${CUSTOM_API_TOKEN}"
      X-API-Key: ${CUSTOM_API_KEY}
```

### 9.4 Main Config with Credential References

```yaml
# rootlift.yaml
# Main configuration file - can be safely committed to Git

version: "1"

# ============================================================
# CREDENTIAL SOURCES
# Tell RootLift where to find credentials
# ============================================================
credential_sources:
  # Primary: local credentials file
  - type: file
    path: ~/.config/rootlift/credentials.yaml
    required: false  # Don't fail if not found

  # Secondary: environment variables
  - type: env
    prefix: ROOTLIFT_CRED_

  # Tertiary: HashiCorp Vault (optional)
  - type: vault
    enabled: ${VAULT_ENABLED:-false}
    address: ${VAULT_ADDR}

  # Quaternary: AWS Secrets Manager (optional)
  - type: aws-secrets-manager
    enabled: ${AWS_SM_ENABLED:-false}
    region: ${AWS_REGION:-us-east-1}

# ============================================================
# HOSTS with Credential References
# ============================================================
hosts:
  # Reference credential by name
  web-prod-1:
    address: 10.0.1.10
    credential: production         # References credentials.production

  web-prod-2:
    address: 10.0.1.11
    credential: production         # Same credential for both

  # Different credential for DB servers
  db-primary:
    address: 10.0.2.10
    credential: production
    credential_override:           # Host-specific override
      user: dbadmin

  db-replica:
    address: 10.0.2.11
    credential: production
    credential_override:
      user: dbreader               # Read-only user for replica

  # Development servers with different credentials
  dev-server:
    address: 192.168.56.10
    credential: dev-servers

  # Legacy server with inline credential (NOT recommended for production)
  legacy:
    address: 10.0.99.10
    user: root
    ssh_key: ~/.ssh/legacy_key     # Inline, not using credential reference
    port: 2222

  # CI/CD server - credentials injected via environment
  ci-target:
    address: ${CI_TARGET_HOST}
    credential: ci-deploy          # Will be loaded from env vars in CI

# ============================================================
# HOST GROUPS
# Logical grouping with shared credentials
# ============================================================
host_groups:
  production-web:
    credential: production
    hosts:
      - address: 10.0.1.10
        name: web-1
      - address: 10.0.1.11
        name: web-2
      - address: 10.0.1.12
        name: web-3

  production-db:
    credential: production
    credential_override:
      user: dbadmin
    hosts:
      - address: 10.0.2.10
        name: db-primary
      - address: 10.0.2.11
        name: db-replica-1
      - address: 10.0.2.12
        name: db-replica-2

  staging:
    credential: staging-servers
    hosts:
      - address: staging-web.internal
        name: staging-web
      - address: staging-db.internal
        name: staging-db

# ============================================================
# JOBS
# Download jobs referencing hosts (which reference credentials)
# ============================================================
jobs:
  # Job using host group
  backup-prod-configs:
    host_group: production-web
    path: nginx-config
    local_path: ./backups/prod/{host}/nginx/
    parallel_hosts: 3

  # Job using specific hosts
  collect-db-logs:
    hosts:
      - db-primary
      - db-replica
    path: postgres-logs
    local_path: ./logs/db/{host}/

  # Job with credential override for specific operation
  fetch-sensitive-data:
    host: db-primary
    credential_override:
      user: security-auditor       # Special user for this job
    path: audit-logs
    local_path: ./audit/{date}/
```

### 9.5 Credential Resolution Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                 Credential Resolution Flow                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Job: fetch-configs                                              │
│  Host: web-prod-1                                                │
│  Credential Reference: "production"                              │
│                                                                  │
│  ┌─────────────────┐                                            │
│  │ 1. Check CLI    │  --key specified?                          │
│  │    Arguments    │────Yes──▶ Use CLI key ──────────────────┐  │
│  └────────┬────────┘                                         │  │
│           │ No                                               │  │
│           ▼                                                  │  │
│  ┌─────────────────┐                                         │  │
│  │ 2. Check Env    │  ROOTLIFT_CRED_PRODUCTION_KEY set?      │  │
│  │    Variables    │────Yes──▶ Use env value ────────────────┤  │
│  └────────┬────────┘                                         │  │
│           │ No                                               │  │
│           ▼                                                  │  │
│  ┌─────────────────┐                                         │  │
│  │ 3. Check Vault  │  Vault enabled + path exists?           │  │
│  │    (if enabled) │────Yes──▶ Fetch from Vault ─────────────┤  │
│  └────────┬────────┘                                         │  │
│           │ No                                               │  │
│           ▼                                                  │  │
│  ┌─────────────────┐                                         │  │
│  │ 4. Check AWS SM │  AWS SM enabled + secret exists?        │  │
│  │    (if enabled) │────Yes──▶ Fetch from AWS ───────────────┤  │
│  └────────┬────────┘                                         │  │
│           │ No                                               │  │
│           ▼                                                  │  │
│  ┌─────────────────┐                                         │  │
│  │ 5. Check        │  credentials.yaml has "production"?     │  │
│  │    Creds File   │────Yes──▶ Load from file ───────────────┤  │
│  └────────┬────────┘                                         │  │
│           │ No                                               │  │
│           ▼                                                  │  │
│  ┌─────────────────┐                                         │  │
│  │ 6. Check Inline │  Host has direct ssh_key?               │  │
│  │    in Config    │────Yes──▶ Use inline ───────────────────┤  │
│  └────────┬────────┘                                         │  │
│           │ No                                               │  │
│           ▼                                                  │  │
│  ┌─────────────────┐                                         │  │
│  │ 7. Use Defaults │  ~/.ssh/id_rsa, ssh-agent               │  │
│  │                 │────Yes──▶ Use default ──────────────────┤  │
│  └────────┬────────┘                                         │  │
│           │ No                                               │  │
│           ▼                                                  │  │
│     ┌───────────┐                                            │  │
│     │   ERROR   │  No credential found                       │  │
│     │   EXIT 3  │                                            │  │
│     └───────────┘                                            │  │
│                                                              │  │
│           ┌──────────────────────────────────────────────────┘  │
│           ▼                                                     │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │              Apply Host-Specific Overrides               │   │
│  │                                                          │   │
│  │  Base credential: production (user=prodadmin)            │   │
│  │  Host override: db-primary (user=dbadmin)                │   │
│  │  Job override: fetch-sensitive (user=security-auditor)   │   │
│  │                                                          │   │
│  │  Final: user=security-auditor, key=production_key        │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 9.6 Environment Variables for Credentials

Pattern: `ROOTLIFT_CRED_<CREDENTIAL_NAME>_<FIELD>`

| Variable | Description |
|----------|-------------|
| `ROOTLIFT_CRED_<name>_KEY` | Path to SSH private key |
| `ROOTLIFT_CRED_<name>_KEY_CONTENT` | Inline SSH private key (base64) |
| `ROOTLIFT_CRED_<name>_PASSPHRASE` | Key passphrase |
| `ROOTLIFT_CRED_<name>_USER` | SSH username |
| `ROOTLIFT_CRED_<name>_PORT` | SSH port |

**Examples:**

```bash
# For credential named "production"
export ROOTLIFT_CRED_PRODUCTION_KEY=/secrets/prod_key
export ROOTLIFT_CRED_PRODUCTION_USER=prodadmin
export ROOTLIFT_CRED_PRODUCTION_PASSPHRASE="secret123"

# For credential named "staging-servers" (hyphens become underscores)
export ROOTLIFT_CRED_STAGING_SERVERS_KEY=/secrets/staging_key

# Inline key (base64 encoded)
export ROOTLIFT_CRED_CI_DEPLOY_KEY_CONTENT=$(base64 -w0 /path/to/key)
```

### 9.7 Placeholder Syntax for Credentials

RootLift поддерживает **placeholder-синтаксис** в credentials.yaml, который позволяет указывать источник значения вместо самого значения. Это делает credentials.yaml **шаблоном**, который можно безопасно коммитить в Git.

#### Supported Placeholders

| Placeholder | Source | Description |
|-------------|--------|-------------|
| `{env:VAR_NAME}` | Environment variable | Value from `$VAR_NAME` |
| `{cli:arg_name}` | CLI argument | Value from `--arg:arg_name=value` |
| `{file:/path/to/file}` | File content | Read content from file |
| `{vault:path/to/secret#field}` | HashiCorp Vault | Fetch from Vault |
| `{aws-sm:secret-id#field}` | AWS Secrets Manager | Fetch from AWS SM |
| `{ask:prompt_text}` | Interactive prompt | Ask user at runtime (interactive mode only) |

#### Placeholder Syntax Rules

```
┌─────────────────────────────────────────────────────────────────┐
│                    Placeholder Syntax                            │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Basic:        {source:name}                                    │
│  With default: {source:name|default_value}                      │
│  Required:     {source:name!}          (fail if not found)      │
│  Optional:     {source:name?}          (empty if not found)     │
│                                                                  │
│  Examples:                                                       │
│  • {env:SSH_USER}              - from env var                   │
│  • {env:SSH_USER|deploy}       - with default "deploy"          │
│  • {env:SSH_KEY!}              - required, fail if missing      │
│  • {cli:db_password}           - from --arg:db_password=xxx     │
│  • {cli:api_token?}            - optional CLI arg               │
│  • {file:~/.ssh/id_rsa}        - read file content              │
│  • {vault:secret/ssh#key}      - Vault path, field "key"        │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

#### Credentials File with Placeholders

```yaml
# credentials.yaml
# This file can be committed to Git - no secrets here!

version: "1"

credentials:
  # --------------------------------------------------------
  # Nginx servers - credentials from environment
  # --------------------------------------------------------
  nginx-servers:
    user: {env:NGINX_SSH_USER|deploy}
    ssh_key: {env:NGINX_SSH_KEY!}              # Required
    ssh_key_passphrase: {env:NGINX_KEY_PASS?}  # Optional

  # --------------------------------------------------------
  # Database servers - credentials from CLI arguments
  # --------------------------------------------------------
  db-servers:
    user: {cli:db_user|dbadmin}
    ssh_key: {cli:db_key!}
    ssh_key_passphrase: {cli:db_key_pass?}

  # --------------------------------------------------------
  # Mixed sources - combine env and CLI
  # --------------------------------------------------------
  production:
    user: {env:PROD_USER|{cli:prod_user|deploy}}  # Nested fallback
    ssh_key: {cli:prod_key|{env:PROD_SSH_KEY}}
    ssh_key_passphrase: {env:PROD_KEY_PASS?}

  # --------------------------------------------------------
  # File-based - read key from file path in env/cli
  # --------------------------------------------------------
  from-file:
    user: {env:FILE_SSH_USER}
    ssh_key: {file:{env:SSH_KEY_PATH}}  # Path from env, content from file
    # Equivalent to: cat $SSH_KEY_PATH

  # --------------------------------------------------------
  # Interactive mode - ask user at runtime
  # --------------------------------------------------------
  interactive:
    user: {ask:Enter SSH username}
    ssh_key: {file:{ask:Path to SSH key}}
    ssh_key_passphrase: {ask:Key passphrase (empty if none)?}

  # --------------------------------------------------------
  # Vault with dynamic path from CLI
  # --------------------------------------------------------
  vault-dynamic:
    source: vault
    vault_path: secret/data/{cli:environment}/ssh
    vault_key_field: private_key
    vault_user_field: username
```

### 9.8 Dynamic CLI Arguments

RootLift поддерживает **динамические CLI аргументы** через префикс `--arg:`. Аргументы могут содержать как **путь к файлу**, так и **само значение** напрямую — это критически важно для CI/CD, где секреты передаются через переменные окружения.

#### Value Types: Path vs Content

```
┌─────────────────────────────────────────────────────────────────┐
│              CLI Argument Value Types                            │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  1. LITERAL VALUE (default)                                      │
│     --arg:name=value                                            │
│     └─▶ Value used as-is                                        │
│     └─▶ For: usernames, passwords, tokens, small strings        │
│                                                                  │
│  2. FILE PATH (prefix @)                                         │
│     --arg:name=@/path/to/file                                   │
│     └─▶ Content read from file                                  │
│     └─▶ For: SSH keys stored on disk                            │
│                                                                  │
│  3. INLINE MULTILINE (quoted)                                    │
│     --arg:name="-----BEGIN OPENSSH..."                          │
│     └─▶ Direct content (from CI secret variable)                │
│     └─▶ For: SSH keys from GitLab/GitHub secrets                │
│                                                                  │
│  4. ENVIRONMENT VARIABLE (prefix $)                              │
│     --arg:name='$ENV_VAR'                                       │
│     └─▶ Value from environment variable                         │
│     └─▶ Explicit env reference (vs implicit in shell)           │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

#### Syntax Reference

| Pattern | Type | Description |
|---------|------|-------------|
| `--arg:name=value` | Literal | Value used directly |
| `--arg:name="value"` | Literal | Quoted value (spaces, special chars) |
| `--arg:name=@/path/to/file` | File | Read content from file |
| `--arg:name=@~/relative/path` | File | File with ~ expansion |
| `--arg:name='$ENV_VAR'` | Env | Read from environment variable |
| `--arg:name=` | Empty | Set to empty string |

#### Examples by Use Case

**1. Local Development (paths to key files):**
```bash
rootlift fetch --config rootlift.yaml \
  --arg:nginx_user=www-data \
  --arg:nginx_key=@~/.ssh/nginx_ed25519 \
  --arg:db_user=postgres \
  --arg:db_key=@~/.ssh/db_ed25519
```

**2. GitLab CI (secrets as variables):**
```yaml
# .gitlab-ci.yml
variables:
  SSH_USER: deploy
  # SSH_PRIVATE_KEY is a GitLab CI/CD variable (masked, protected)

fetch-configs:
  script:
    # Key content passed directly from CI variable
    - rootlift fetch --config rootlift.yaml
        --arg:ssh_user="$SSH_USER"
        --arg:ssh_key="$SSH_PRIVATE_KEY"
```

```bash
# What GitLab CI actually runs (after variable expansion):
rootlift fetch --config rootlift.yaml \
  --arg:ssh_user="deploy" \
  --arg:ssh_key="-----BEGIN OPENSSH PRIVATE KEY-----
b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAA...
-----END OPENSSH PRIVATE KEY-----"
```

**3. GitHub Actions (secrets from environment):**
```yaml
# .github/workflows/fetch.yml
jobs:
  fetch:
    steps:
      - name: Fetch configs
        env:
          SSH_KEY: ${{ secrets.SSH_PRIVATE_KEY }}
          SSH_USER: ${{ secrets.SSH_USER }}
        run: |
          rootlift fetch --config rootlift.yaml \
            --arg:ssh_user="$SSH_USER" \
            --arg:ssh_key="$SSH_KEY"
```

**4. Mixed (some from file, some inline):**
```bash
rootlift fetch --config rootlift.yaml \
  --arg:nginx_user=www-data \
  --arg:nginx_key=@/etc/rootlift/nginx.key \
  --arg:db_user=postgres \
  --arg:db_key="$DB_SSH_KEY" \
  --arg:db_pass="$DB_KEY_PASSPHRASE"
```

**5. Explicit environment variable reference:**
```bash
# Using $ prefix for explicit env var reference
rootlift fetch --config rootlift.yaml \
  --arg:ssh_user='$DEPLOY_USER' \
  --arg:ssh_key='$DEPLOY_SSH_KEY' \
  --arg:ssh_pass='$DEPLOY_KEY_PASS'

# Equivalent to (but more explicit):
rootlift fetch --config rootlift.yaml \
  --arg:ssh_user="$DEPLOY_USER" \
  --arg:ssh_key="$DEPLOY_SSH_KEY" \
  --arg:ssh_pass="$DEPLOY_KEY_PASS"
```

#### Auto-Detection Logic

RootLift автоматически определяет тип значения:

```
┌─────────────────────────────────────────────────────────────────┐
│                Value Type Auto-Detection                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Input: --arg:ssh_key=<value>                                   │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │ Does value start with "@"?                               │    │
│  └─────────────────────┬───────────────────────────────────┘    │
│                        │                                         │
│           Yes ─────────┼───────── No                            │
│           │            │           │                             │
│           ▼            │           ▼                             │
│  ┌─────────────┐       │  ┌─────────────────────────────────┐   │
│  │ FILE MODE   │       │  │ Does value contain newlines     │   │
│  │             │       │  │ AND look like PEM/SSH key?      │   │
│  │ Read from:  │       │  └─────────────┬───────────────────┘   │
│  │ @/path/file │       │                │                       │
│  └─────────────┘       │       Yes ─────┼───────── No           │
│                        │       │        │           │           │
│                        │       ▼        │           ▼           │
│                        │  ┌─────────┐   │   ┌─────────────┐     │
│                        │  │ CONTENT │   │   │ LITERAL     │     │
│                        │  │ MODE    │   │   │ MODE        │     │
│                        │  │         │   │   │             │     │
│                        │  │ Use     │   │   │ Use value   │     │
│                        │  │ as-is   │   │   │ as-is       │     │
│                        │  │ (key    │   │   │ (username,  │     │
│                        │  │ content)│   │   │ password)   │     │
│                        │  └─────────┘   │   └─────────────┘     │
│                        │                │                       │
│  Note: Values starting with "-----BEGIN" are auto-detected      │
│  as key content even without explicit indicators                │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

#### Credentials File with CLI Placeholders

**credentials.yaml:**
```yaml
version: "1"

credentials:
  # All values from CLI - works with both paths and content
  webservers:
    user: {cli:web_user|deploy}
    ssh_key: {cli:web_key!}           # Required: path OR content
    ssh_key_passphrase: {cli:web_pass?}

  databases:
    user: {cli:db_user|postgres}
    ssh_key: {cli:db_key!}            # Required: path OR content
    ssh_key_passphrase: {cli:db_pass?}
```

#### CI/CD Complete Examples

**GitLab CI:**
```yaml
# .gitlab-ci.yml
stages:
  - fetch

variables:
  ROOTLIFT_LOG_FORMAT: json

fetch-production:
  stage: fetch
  image: rootlift:latest
  variables:
    # These come from GitLab CI/CD Settings > Variables
    # SSH_KEY_CONTENT: <masked variable with key content>
    # DB_KEY_CONTENT: <masked variable with key content>
  script:
    - |
      rootlift fetch --config rootlift.yaml \
        --job production-backup \
        --arg:web_user=deploy \
        --arg:web_key="$SSH_KEY_CONTENT" \
        --arg:db_user=postgres \
        --arg:db_key="$DB_KEY_CONTENT" \
        --arg:db_pass="$DB_KEY_PASSPHRASE"
  artifacts:
    paths:
      - ./backups/
```

**GitHub Actions:**
```yaml
# .github/workflows/fetch.yml
name: Fetch Production Configs

on:
  workflow_dispatch:
  schedule:
    - cron: '0 2 * * *'

jobs:
  fetch:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Install RootLift
        run: pip install rootlift

      - name: Fetch configs
        env:
          WEB_SSH_KEY: ${{ secrets.WEB_SSH_PRIVATE_KEY }}
          DB_SSH_KEY: ${{ secrets.DB_SSH_PRIVATE_KEY }}
          DB_KEY_PASS: ${{ secrets.DB_KEY_PASSPHRASE }}
        run: |
          rootlift fetch --config rootlift.yaml \
            --job production-backup \
            --arg:web_user=deploy \
            --arg:web_key="$WEB_SSH_KEY" \
            --arg:db_user=postgres \
            --arg:db_key="$DB_SSH_KEY" \
            --arg:db_pass="$DB_KEY_PASS"

      - uses: actions/upload-artifact@v4
        with:
          name: production-configs
          path: ./backups/
```

**Jenkins Pipeline:**
```groovy
pipeline {
    agent any

    environment {
        WEB_SSH_KEY = credentials('web-ssh-private-key')
        DB_SSH_KEY = credentials('db-ssh-private-key')
        DB_KEY_PASS = credentials('db-key-passphrase')
    }

    stages {
        stage('Fetch') {
            steps {
                sh '''
                    rootlift fetch --config rootlift.yaml \
                        --job production-backup \
                        --arg:web_user=deploy \
                        --arg:web_key="$WEB_SSH_KEY" \
                        --arg:db_user=postgres \
                        --arg:db_key="$DB_SSH_KEY" \
                        --arg:db_pass="$DB_KEY_PASS"
                '''
            }
        }
    }
}
```

**Docker / docker-compose:**
```yaml
# docker-compose.yml
services:
  rootlift:
    image: rootlift:latest
    environment:
      - SSH_USER=deploy
      - SSH_KEY=${SSH_PRIVATE_KEY}  # From .env or shell
    volumes:
      - ./rootlift.yaml:/app/rootlift.yaml:ro
      - ./output:/output
    command: >
      fetch --config /app/rootlift.yaml
      --arg:ssh_user="$$SSH_USER"
      --arg:ssh_key="$$SSH_KEY"
      --local-path /output/
```

```bash
# Run with environment variables
SSH_PRIVATE_KEY="$(cat ~/.ssh/id_ed25519)" docker-compose run rootlift
```

#### Security Notes

```
┌─────────────────────────────────────────────────────────────────┐
│           Security Considerations for CLI Arguments              │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ⚠️  CLI arguments may be visible in:                           │
│      • Process list (ps aux)                                    │
│      • Shell history                                            │
│      • CI/CD logs (if not masked)                               │
│                                                                  │
│  ✓ Best practices:                                              │
│      • Use CI/CD masked variables for secrets                   │
│      • Prefer environment variables over direct CLI values      │
│      • Use --arg:key=@/path for local file references           │
│      • Never echo/print secret values in scripts                │
│                                                                  │
│  ✓ CI/CD platforms auto-mask:                                   │
│      • GitLab: Variables marked as "Masked"                     │
│      • GitHub: All secrets.* are auto-masked                    │
│      • Jenkins: credentials() helper masks values               │
│                                                                  │
│  ✓ RootLift protections:                                        │
│      • Never logs credential values (only names/references)     │
│      • Clears sensitive data from memory after use              │
│      • Warns if secrets appear to be logged                     │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 9.9 Placeholder Resolution Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                  Placeholder Resolution Flow                     │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Input: ssh_key: {cli:db_key|{env:DB_KEY|~/.ssh/id_rsa}}        │
│                                                                  │
│  Step 1: Parse placeholder                                       │
│          ┌─────────────────────────────────────────┐            │
│          │ Type: cli                               │            │
│          │ Name: db_key                            │            │
│          │ Fallback: {env:DB_KEY|~/.ssh/id_rsa}   │            │
│          └─────────────────────────────────────────┘            │
│                                                                  │
│  Step 2: Try primary source (cli:db_key)                        │
│          └─▶ Check --arg:db_key=... in CLI args                 │
│          └─▶ Found? → Use value → DONE                          │
│          └─▶ Not found? → Continue to fallback                  │
│                                                                  │
│  Step 3: Parse fallback {env:DB_KEY|~/.ssh/id_rsa}              │
│          ┌─────────────────────────────────────────┐            │
│          │ Type: env                               │            │
│          │ Name: DB_KEY                            │            │
│          │ Fallback: ~/.ssh/id_rsa                │            │
│          └─────────────────────────────────────────┘            │
│                                                                  │
│  Step 4: Try env source (env:DB_KEY)                            │
│          └─▶ Check $DB_KEY environment variable                 │
│          └─▶ Found? → Use value → DONE                          │
│          └─▶ Not found? → Continue to fallback                  │
│                                                                  │
│  Step 5: Use literal fallback                                    │
│          └─▶ ~/.ssh/id_rsa                                      │
│          └─▶ DONE                                               │
│                                                                  │
│  Error Handling:                                                 │
│  • {cli:name!} (required) → Error if not found                  │
│  • {cli:name?} (optional) → Empty string if not found           │
│  • {cli:name}  (default)  → Error if not found and no fallback  │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 9.10 Credentials Template Patterns

#### Pattern 1: Full Environment-Based (CI/CD)

```yaml
# credentials.yaml - for CI/CD pipelines
credentials:
  default:
    user: {env:SSH_USER!}
    ssh_key: {env:SSH_KEY_PATH!}
    ssh_key_passphrase: {env:SSH_KEY_PASS?}
```

```bash
# GitHub Actions / GitLab CI
export SSH_USER=deploy
export SSH_KEY_PATH=/tmp/ssh_key
export SSH_KEY_PASS=""
echo "$SSH_PRIVATE_KEY" > /tmp/ssh_key
chmod 600 /tmp/ssh_key

rootlift fetch --config rootlift.yaml
```

#### Pattern 2: Full CLI-Based (Interactive/Scripts)

```yaml
# credentials.yaml - all from CLI
credentials:
  servers:
    user: {cli:user|deploy}
    ssh_key: {cli:key!}
    ssh_key_passphrase: {cli:pass?}
```

```bash
# Script or manual invocation
rootlift fetch --config rootlift.yaml \
  --arg:user=admin \
  --arg:key=~/.ssh/server_key \
  --arg:pass="mypassphrase"
```

#### Pattern 3: Mixed (Dev/Prod Split)

```yaml
# credentials.yaml - different sources per environment
credentials:
  development:
    user: {env:DEV_USER|developer}
    ssh_key: {file:~/.ssh/dev_key}  # Local file, no env needed

  production:
    user: {cli:prod_user!}          # Must be explicit
    ssh_key: {cli:prod_key!}
    ssh_key_passphrase: {vault:secret/prod#passphrase}
```

#### Pattern 4: Service-Specific Credentials

```yaml
# credentials.yaml - one credential per service
credentials:
  nginx:
    user: {cli:nginx_user|www-data}
    ssh_key: {cli:nginx_key|{env:NGINX_KEY}}

  postgresql:
    user: {cli:pg_user|postgres}
    ssh_key: {cli:pg_key|{env:PG_KEY}}

  redis:
    user: {cli:redis_user|redis}
    ssh_key: {cli:redis_key|{env:REDIS_KEY}}

  elasticsearch:
    user: {cli:es_user|elastic}
    ssh_key: {cli:es_key|{env:ES_KEY}}
```

```bash
# Fetch from all services
rootlift fetch --config rootlift.yaml \
  --arg:nginx_key=/keys/nginx.pem \
  --arg:pg_key=/keys/postgres.pem \
  --arg:redis_key=/keys/redis.pem \
  --arg:es_key=/keys/elastic.pem
```

### 9.11 HashiCorp Vault Integration

```yaml
# credentials.yaml - Vault configuration

vault:
  address: https://vault.example.com:8200
  auth_method: approle
  role_id: ${VAULT_ROLE_ID}
  secret_id: ${VAULT_SECRET_ID}
  namespace: "production"
  timeout: 30
  tls_verify: true
  ca_cert: /etc/ssl/vault-ca.pem  # Optional custom CA

credentials:
  # Credential that loads from Vault
  production-from-vault:
    source: vault
    vault_path: secret/data/rootlift/production
    # Vault secret structure:
    # {
    #   "ssh_key": "-----BEGIN OPENSSH PRIVATE KEY-----...",
    #   "ssh_user": "deploy",
    #   "ssh_passphrase": "optional"
    # }
    vault_key_field: ssh_key           # Field containing private key
    vault_user_field: ssh_user         # Field containing username
    vault_passphrase_field: ssh_passphrase  # Optional

  # Different Vault path per environment
  multi-env-vault:
    source: vault
    vault_path: secret/data/rootlift/${ENVIRONMENT}
    vault_key_field: ssh_key
```

**Vault Secret Structure:**

```json
{
  "ssh_key": "-----BEGIN OPENSSH PRIVATE KEY-----\nb3BlbnNzaC1...\n-----END OPENSSH PRIVATE KEY-----",
  "ssh_user": "deploy",
  "ssh_passphrase": "optional-passphrase",
  "metadata": {
    "created_by": "terraform",
    "rotation_date": "2026-02-01"
  }
}
```

### 9.12 AWS Secrets Manager Integration

```yaml
# credentials.yaml - AWS SM configuration

aws:
  region: us-east-1
  # IAM credentials resolved automatically:
  # 1. Environment variables (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY)
  # 2. IAM Role (EC2 instance profile, ECS task role)
  # 3. AWS credentials file (~/.aws/credentials)

credentials:
  # Credential that loads from AWS Secrets Manager
  production-from-aws:
    source: aws-secrets-manager
    secret_id: rootlift/production-ssh
    region: us-east-1                  # Optional, uses default if not set
    version_stage: AWSCURRENT          # Or specific version ID
    # AWS secret structure (JSON):
    # {
    #   "ssh_key": "-----BEGIN OPENSSH...",
    #   "ssh_user": "deploy"
    # }
    key_field: ssh_key
    user_field: ssh_user
    passphrase_field: ssh_passphrase   # Optional

  # Binary secret (key stored as binary, not JSON)
  binary-key-from-aws:
    source: aws-secrets-manager
    secret_id: rootlift/prod-key-binary
    binary: true                       # Treat as binary SSH key
    user: deploy                       # User specified here, not in secret
```

### 9.13 Credential Caching and Refresh

```
┌─────────────────────────────────────────────────────────────────┐
│                   Credential Lifecycle                           │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─────────────┐      ┌─────────────┐      ┌─────────────┐     │
│  │    Load     │ ───▶ │    Cache    │ ───▶ │     Use     │     │
│  │             │      │  (in-memory)│      │             │     │
│  └─────────────┘      └──────┬──────┘      └─────────────┘     │
│                              │                                  │
│                              │ TTL expired?                     │
│                              ▼                                  │
│                       ┌─────────────┐                           │
│                       │   Refresh   │                           │
│                       │  (Vault/AWS)│                           │
│                       └─────────────┘                           │
│                                                                  │
│  Cache Settings:                                                │
│  • File credentials: No expiry (loaded once)                    │
│  • Vault credentials: TTL from lease or config (default 1h)     │
│  • AWS credentials: TTL 1h (configurable)                       │
│  • Environment: No expiry (loaded once)                         │
│                                                                  │
│  Security:                                                       │
│  • Credentials stored in memory only                            │
│  • Never written to disk during execution                       │
│  • Cleared on process exit                                      │
│  • Passphrase used once to decrypt key, then discarded          │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 9.14 Multi-Host Credential Mapping Example

**Scenario:** 3 environments, 9 servers, 4 credential sets

```yaml
# rootlift.yaml

credential_sources:
  - type: file
    path: ./credentials.yaml

host_groups:
  # Production: 3 web + 1 DB, uses "prod" credential
  production:
    credential: prod
    hosts:
      - { name: prod-web-1, address: 10.0.1.10 }
      - { name: prod-web-2, address: 10.0.1.11 }
      - { name: prod-web-3, address: 10.0.1.12 }
      - { name: prod-db, address: 10.0.2.10, credential_override: { user: dbadmin } }

  # Staging: 2 servers, uses "staging" credential
  staging:
    credential: staging
    hosts:
      - { name: staging-web, address: 10.1.1.10 }
      - { name: staging-db, address: 10.1.2.10 }

  # Development: 2 servers, uses "dev" credential
  development:
    credential: dev
    hosts:
      - { name: dev-web, address: 192.168.56.10 }
      - { name: dev-db, address: 192.168.56.11 }

  # Legacy: 1 server, uses dedicated "legacy" credential
  legacy:
    credential: legacy
    hosts:
      - { name: old-server, address: 10.99.1.10, port: 2222 }

jobs:
  # Fetch from all environments
  collect-all-logs:
    host_groups:
      - production
      - staging
      - development
    path: app-logs
    local_path: ./logs/{host_group}/{host}/
    parallel_hosts: 5

  # Production only, parallel
  prod-config-backup:
    host_group: production
    paths:
      - nginx-config
      - app-config
    local_path: ./backups/prod/{date}/{host}/
    parallel_hosts: 4
```

```yaml
# credentials.yaml

version: "1"

credentials:
  prod:
    ssh_key: ${PROD_SSH_KEY_PATH:-~/.ssh/prod_ed25519}
    ssh_key_passphrase: ${PROD_KEY_PASSPHRASE}
    default_user: deploy

  staging:
    ssh_key: ~/.ssh/staging_ed25519
    default_user: deploy

  dev:
    ssh_key: ~/.ssh/dev_ed25519
    default_user: vagrant

  legacy:
    ssh_key: ~/.ssh/legacy_rsa
    default_user: root
```

### 9.15 CI/CD Credential Injection Patterns

#### GitHub Actions

```yaml
# .github/workflows/fetch.yml

jobs:
  fetch:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Setup credentials
        run: |
          # Write SSH key from secret
          mkdir -p ~/.ssh
          echo "${{ secrets.PROD_SSH_KEY }}" > ~/.ssh/prod_key
          chmod 600 ~/.ssh/prod_key

          # Create credentials file
          cat > ~/.config/rootlift/credentials.yaml << 'EOF'
          version: "1"
          credentials:
            production:
              ssh_key: ~/.ssh/prod_key
              default_user: deploy
          EOF
          chmod 600 ~/.config/rootlift/credentials.yaml

      - name: Fetch files
        run: rootlift fetch --config rootlift.yaml --job prod-backup

      # Alternative: Use environment variables only
      - name: Fetch with env vars
        env:
          ROOTLIFT_CRED_PRODUCTION_KEY: ~/.ssh/prod_key
          ROOTLIFT_CRED_PRODUCTION_USER: deploy
        run: rootlift fetch --config rootlift.yaml --job prod-backup
```

#### GitLab CI

```yaml
# .gitlab-ci.yml

variables:
  ROOTLIFT_CRED_PRODUCTION_USER: deploy

fetch-job:
  stage: fetch
  before_script:
    # Inject key from CI variable
    - mkdir -p ~/.ssh
    - echo "$PROD_SSH_KEY" > ~/.ssh/prod_key
    - chmod 600 ~/.ssh/prod_key
    - export ROOTLIFT_CRED_PRODUCTION_KEY=~/.ssh/prod_key
  script:
    - rootlift fetch --config rootlift.yaml --job prod-backup
```

#### Docker / Kubernetes

```yaml
# docker-compose.yml

services:
  rootlift:
    image: rootlift:latest
    environment:
      - ROOTLIFT_CRED_PRODUCTION_KEY=/secrets/ssh_key
      - ROOTLIFT_CRED_PRODUCTION_USER=deploy
    volumes:
      - ./rootlift.yaml:/app/rootlift.yaml:ro
      - /path/to/ssh_key:/secrets/ssh_key:ro
    command: fetch --config /app/rootlift.yaml --job prod-backup
```

```yaml
# kubernetes secret + deployment

apiVersion: v1
kind: Secret
metadata:
  name: rootlift-creds
type: Opaque
data:
  ssh_key: <base64-encoded-key>

---
apiVersion: batch/v1
kind: Job
metadata:
  name: rootlift-fetch
spec:
  template:
    spec:
      containers:
        - name: rootlift
          image: rootlift:latest
          env:
            - name: ROOTLIFT_CRED_PRODUCTION_KEY
              value: /secrets/ssh_key
            - name: ROOTLIFT_CRED_PRODUCTION_USER
              value: deploy
          volumeMounts:
            - name: ssh-key
              mountPath: /secrets
              readOnly: true
            - name: config
              mountPath: /app
              readOnly: true
          command: ["rootlift", "fetch", "--config", "/app/rootlift.yaml"]
      volumes:
        - name: ssh-key
          secret:
            secretName: rootlift-creds
            defaultMode: 0600
        - name: config
          configMap:
            name: rootlift-config
      restartPolicy: Never
```

### 9.16 Security Best Practices for Credentials

```
┌─────────────────────────────────────────────────────────────────┐
│              Credential Security Checklist                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  File Permissions:                                               │
│  ✓ credentials.yaml: 600 (owner read/write only)                │
│  ✓ SSH keys: 600                                                 │
│  ✓ Parent directories: 700                                       │
│  ✗ NEVER: world-readable credentials                            │
│                                                                  │
│  Version Control:                                                │
│  ✓ rootlift.yaml: OK to commit (no secrets)                     │
│  ✓ Add to .gitignore: credentials.yaml, *.pem, *.key            │
│  ✗ NEVER: commit credentials.yaml or SSH keys                   │
│                                                                  │
│  Key Management:                                                 │
│  ✓ Use Ed25519 keys (preferred) or RSA 4096-bit                 │
│  ✓ Use separate keys per environment (prod/staging/dev)         │
│  ✓ Rotate keys every 90 days                                    │
│  ✓ Use passphrase for interactive use                           │
│  ✗ NEVER: share keys between users                              │
│  ✗ NEVER: use same key for different security levels            │
│                                                                  │
│  Secrets Managers:                                               │
│  ✓ Production: Use Vault or AWS SM                              │
│  ✓ Enable audit logging                                         │
│  ✓ Use short TTLs for dynamic credentials                       │
│  ✓ Implement break-glass procedures                             │
│                                                                  │
│  CI/CD:                                                          │
│  ✓ Use platform secret management (GitHub Secrets, etc.)        │
│  ✓ Inject secrets at runtime, not build time                    │
│  ✓ Mask secrets in logs                                         │
│  ✗ NEVER: log or echo credential values                         │
│                                                                  │
│  Monitoring:                                                     │
│  ✓ Alert on credential access failures                          │
│  ✓ Log credential usage (not values) for audit                  │
│  ✓ Monitor for credential stuffing attempts                     │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 10. Backend Selection Logic

### 10.1 Decision Flowchart

```
                    ┌─────────────────────┐
                    │  Backend Selection  │
                    │        Start        │
                    └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │ --backend specified?│
                    └──────────┬──────────┘
                               │
              ┌────────────────┼────────────────┐
              │ yes            │ no             │
              ▼                ▼                │
    ┌─────────────────┐ ┌─────────────────┐    │
    │ backend=rsync?  │ │  Detect OS      │    │
    └────────┬────────┘ └────────┬────────┘    │
             │                   │             │
      ┌──────┴──────┐     ┌──────┴──────┐     │
      │ yes         │ no  │             │     │
      ▼             ▼     ▼             │     │
┌──────────┐  ┌──────────┐ ┌───────────────┐  │
│ Check    │  │  Use     │ │ OS=Windows?   │  │
│ rsync    │  │ Paramiko │ └───────┬───────┘  │
│ available│  │          │         │          │
└────┬─────┘  └──────────┘  ┌──────┴──────┐   │
     │                      │ yes         │ no│
     ▼                      ▼             ▼   │
┌──────────┐         ┌──────────┐  ┌──────────┐
│ rsync    │         │  Use     │  │ Check    │
│ found?   │         │ Paramiko │  │ rsync    │
└────┬─────┘         └──────────┘  │ available│
     │                             └────┬─────┘
  ┌──┴──┐                               │
  │yes  │no                          ┌──┴──┐
  ▼     ▼                            │yes  │no
┌────┐ ┌─────────────┐               ▼     ▼
│Use │ │    Error:   │          ┌──────┐ ┌──────────┐
│rsync│ │rsync forced│          │ Use  │ │   Use    │
└────┘ │but not found│          │rsync │ │ Paramiko │
       └─────────────┘          └──────┘ │(fallback)│
                                         └──────────┘
```

### 10.2 Backend Capabilities Comparison

| Feature | Paramiko | Rsync |
|---------|----------|-------|
| Windows support | Yes | No (native) |
| Linux/macOS support | Yes | Yes |
| Partial resume | No | Yes |
| Delta sync | No | Yes |
| Bandwidth limit | Yes (application-level) | Yes (native) |
| Preserve permissions | Yes | Yes |
| Preserve timestamps | Yes | Yes |
| Large file handling | Memory-intensive | Efficient |
| Directory sync | Via tar | Native |
| Progress reporting | Yes | Yes |
| Checksum verification | Separate command | Built-in |

### 10.3 Backend-Specific Commands

**Paramiko Backend - Remote Commands:**

```bash
# Single file (< 100MB)
sudo cat /path/to/file

# Single file (>= 100MB, chunked)
sudo dd if=/path/to/file bs=1M skip=N count=1

# Directory
sudo tar -czf - /path/to/directory

# Checksum
sudo sha256sum /path/to/file
```

**Rsync Backend - Local Command:**

```bash
rsync -avz --progress \
  --rsync-path="sudo rsync" \
  -e "ssh -i /path/to/key -o StrictHostKeyChecking=yes" \
  --bwlimit=1024 \
  user@host:/remote/path /local/path
```

---

## 11. Error Handling Strategy

### 11.1 Error Classification

```
┌─────────────────────────────────────────────────────────────────┐
│                     Error Categories                             │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  CONNECTIVITY ERRORS (Retryable)                                │
│  ├─ ConnectionRefused     - Host not reachable                  │
│  ├─ ConnectionTimeout     - Network timeout                     │
│  ├─ HostUnreachable       - No route to host                    │
│  └─ SSHException          - Protocol error                      │
│                                                                  │
│  AUTHENTICATION ERRORS (Non-retryable)                          │
│  ├─ AuthenticationFailed  - Invalid credentials                 │
│  ├─ HostKeyMismatch       - MITM warning                        │
│  ├─ HostKeyUnknown        - Unknown host (strict mode)          │
│  └─ KeyLoadError          - Cannot read private key             │
│                                                                  │
│  PERMISSION ERRORS (Non-retryable)                              │
│  ├─ SudoPasswordRequired  - NOPASSWD not configured             │
│  ├─ SudoNotAllowed        - Command not in sudoers              │
│  └─ FilePermissionDenied  - Cannot read file                    │
│                                                                  │
│  RESOURCE ERRORS (Depends on cause)                             │
│  ├─ FileNotFound          - Remote path doesn't exist           │
│  ├─ DiskFull              - No space on local disk              │
│  ├─ MemoryError           - Out of memory (large file)          │
│  └─ QuotaExceeded         - User quota exceeded                 │
│                                                                  │
│  TRANSFER ERRORS (Retryable)                                    │
│  ├─ TransferInterrupted   - Connection lost mid-transfer        │
│  ├─ ChecksumMismatch      - Integrity check failed              │
│  └─ TimeoutExceeded       - Operation timed out                 │
│                                                                  │
│  CONFIGURATION ERRORS (Non-retryable)                           │
│  ├─ InvalidConfig         - Malformed config file               │
│  ├─ MissingParameter      - Required parameter not provided     │
│  └─ BackendUnavailable    - Requested backend not available     │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 11.2 Error Response Actions

| Error Type | Action | User Notification |
|------------|--------|-------------------|
| Connectivity | Retry with backoff | Log warning, continue |
| Authentication | Abort immediately | Error message with fix suggestion |
| Permission | Abort immediately | Error message with sudoers hint |
| Resource | Depends on type | Specific guidance |
| Transfer | Retry with backoff | Log warning, continue |
| Configuration | Abort immediately | Error with config location |

### 11.3 Error Message Format

```
ERROR [2026-01-16 10:30:45] AuthenticationFailed
  Host: server1.example.com
  User: deploy
  Key:  ~/.ssh/id_rsa

  The SSH server rejected our authentication.

  Possible causes:
  - The SSH key is not authorized on the server
  - The username is incorrect
  - The key file permissions are too open (should be 600)

  Suggested actions:
  1. Verify the key is in ~/.ssh/authorized_keys on the server
  2. Check key file permissions: chmod 600 ~/.ssh/id_rsa
  3. Test manually: ssh -i ~/.ssh/id_rsa deploy@server1.example.com
```

---

## 12. Retry Strategy

### 12.1 Exponential Backoff with Jitter

```
┌─────────────────────────────────────────────────────────────────┐
│                    Retry Timing Formula                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  delay = min(base_delay * (2 ^ attempt) + random_jitter,        │
│              max_delay)                                          │
│                                                                  │
│  Where:                                                          │
│    base_delay   = --retry-delay (default: 5 seconds)            │
│    attempt      = 0, 1, 2, ... (0-indexed)                      │
│    random_jitter = random(0, base_delay * 0.5)                  │
│    max_delay    = 300 seconds (5 minutes)                       │
│                                                                  │
│  Example with base_delay=5, max_retries=4:                      │
│                                                                  │
│  Attempt 1: 5 * 2^0 + jitter = ~5-7 seconds                     │
│  Attempt 2: 5 * 2^1 + jitter = ~10-12 seconds                   │
│  Attempt 3: 5 * 2^2 + jitter = ~20-22 seconds                   │
│  Attempt 4: 5 * 2^3 + jitter = ~40-42 seconds                   │
│                                                                  │
│  Total max wait before giving up: ~77-83 seconds                │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 12.2 Retry Decision Matrix

| Error Type | Retry? | Max Attempts | Notes |
|------------|--------|--------------|-------|
| ConnectionRefused | Yes | 3 | Host might be booting |
| ConnectionTimeout | Yes | 3 | Network congestion |
| TransferInterrupted | Yes | 3 | Use resume if rsync |
| ChecksumMismatch | Yes | 2 | Re-download entirely |
| AuthenticationFailed | No | 0 | Fix config first |
| PermissionDenied | No | 0 | Fix sudoers first |
| FileNotFound | No | 0 | Wrong path |
| HostKeyMismatch | No | 0 | Security issue |

### 12.3 Retry Flow

```
┌─────────────┐
│ Start Job   │
└──────┬──────┘
       │
       ▼
┌─────────────┐     ┌─────────────┐
│   Execute   │────▶│   Success   │────▶ Done
│  Transfer   │     └─────────────┘
└──────┬──────┘
       │ Error
       ▼
┌─────────────┐     ┌─────────────┐
│  Retryable? │─No─▶│    Fail     │────▶ Exit
└──────┬──────┘     └─────────────┘
       │ Yes
       ▼
┌─────────────┐     ┌─────────────┐
│  Attempts   │─No─▶│    Fail     │────▶ Exit
│  < Max?     │     │ (exhausted) │
└──────┬──────┘     └─────────────┘
       │ Yes
       ▼
┌─────────────┐
│   Wait      │
│  (backoff)  │
└──────┬──────┘
       │
       └──────────────────┐
                          │
       ┌──────────────────┘
       ▼
┌─────────────┐
│  Execute    │ (loop back)
│  Transfer   │
└─────────────┘
```

---

## 13. Logging and Observability

### 13.1 Log Levels

| Level | Usage |
|-------|-------|
| `DEBUG` | Detailed execution trace, SSH protocol details |
| `INFO` | Normal operation: start, progress, completion |
| `WARNING` | Recoverable issues: retries, fallbacks |
| `ERROR` | Failed operations, non-recoverable errors |

### 13.2 Text Log Format

```
2026-01-16 10:30:45 INFO  [fetch] Starting download from server1.example.com
2026-01-16 10:30:45 DEBUG [ssh] Connecting to server1.example.com:22
2026-01-16 10:30:46 DEBUG [ssh] Authentication successful (key: ~/.ssh/id_rsa)
2026-01-16 10:30:46 DEBUG [ssh] Host key verified (SHA256:abc123...)
2026-01-16 10:30:46 INFO  [paramiko] Executing: sudo cat /var/log/secure
2026-01-16 10:30:47 INFO  [transfer] Progress: 45% (2.3 MB / 5.1 MB) @ 1.2 MB/s
2026-01-16 10:30:48 INFO  [transfer] Progress: 90% (4.6 MB / 5.1 MB) @ 1.1 MB/s
2026-01-16 10:30:49 INFO  [transfer] Complete: 5.1 MB in 3.2s (1.6 MB/s)
2026-01-16 10:30:49 INFO  [checksum] Verifying SHA256...
2026-01-16 10:30:50 INFO  [checksum] OK: abc123def456...
2026-01-16 10:30:50 INFO  [fetch] Success: /var/log/secure -> ./logs/secure.log
```

### 13.3 JSON Log Format (NDJSON)

```json
{"ts":"2026-01-16T10:30:45.123Z","level":"INFO","component":"fetch","msg":"Starting download","host":"server1.example.com","remote_path":"/var/log/secure"}
{"ts":"2026-01-16T10:30:46.456Z","level":"DEBUG","component":"ssh","msg":"Authentication successful","method":"publickey","key":"~/.ssh/id_rsa"}
{"ts":"2026-01-16T10:30:47.789Z","level":"INFO","component":"transfer","msg":"Progress","percent":45,"bytes_transferred":2411724,"bytes_total":5347737,"speed_bps":1258291}
{"ts":"2026-01-16T10:30:50.012Z","level":"INFO","component":"fetch","msg":"Success","host":"server1.example.com","remote_path":"/var/log/secure","local_path":"./logs/secure.log","bytes":5347737,"duration_ms":4889,"checksum":"sha256:abc123def456"}
```

### 13.4 Final Report (JSON)

```json
{
  "version": "1.0.0",
  "start_time": "2026-01-16T10:30:45Z",
  "end_time": "2026-01-16T10:31:15Z",
  "duration_seconds": 30,
  "summary": {
    "total_jobs": 5,
    "successful": 4,
    "failed": 1,
    "bytes_transferred": 52428800,
    "exit_code": 8
  },
  "jobs": [
    {
      "host": "server1.example.com",
      "remote_path": "/var/log/secure",
      "local_path": "./logs/server1/secure.log",
      "status": "success",
      "bytes": 5347737,
      "duration_ms": 4889,
      "checksum": "sha256:abc123...",
      "backend": "paramiko",
      "retries": 0
    },
    {
      "host": "server2.example.com",
      "remote_path": "/var/log/secure",
      "local_path": "./logs/server2/secure.log",
      "status": "failed",
      "error": {
        "type": "AuthenticationFailed",
        "message": "SSH key not authorized",
        "retryable": false
      },
      "retries": 0
    }
  ]
}
```

### 13.5 Progress Reporting

**Console Progress (interactive terminal):**

```
server1.example.com:/var/log/secure
  [████████████████████░░░░░░░░░░] 67% 3.4/5.1 MB @ 1.2 MB/s ETA 0:01

server2.example.com:/var/log/messages
  [██████░░░░░░░░░░░░░░░░░░░░░░░░] 20% 12.0/60.0 MB @ 2.4 MB/s ETA 0:20

Overall: 2/5 complete, 2 in progress, 1 pending
```

**Non-interactive Progress (CI/logs):**

```
[10:30:47] server1: /var/log/secure - 25% (1.3/5.1 MB)
[10:30:48] server1: /var/log/secure - 50% (2.6/5.1 MB)
[10:30:49] server1: /var/log/secure - 75% (3.8/5.1 MB)
[10:30:50] server1: /var/log/secure - 100% (5.1/5.1 MB) DONE
```

---

## 14. CI/CD Integration

### 14.1 GitHub Actions

```yaml
# .github/workflows/fetch-logs.yml
name: Fetch Server Logs

on:
  schedule:
    - cron: '0 2 * * *'  # Daily at 2 AM
  workflow_dispatch:
    inputs:
      host:
        description: 'Target host'
        required: true
      path:
        description: 'Remote path to fetch'
        required: true

jobs:
  fetch:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install RootLift
        run: pip install rootlift

      - name: Configure SSH key
        run: |
          mkdir -p ~/.ssh
          echo "${{ secrets.SSH_PRIVATE_KEY }}" > ~/.ssh/rootlift_key
          chmod 600 ~/.ssh/rootlift_key
          echo "${{ secrets.SSH_KNOWN_HOSTS }}" > ~/.ssh/known_hosts

      - name: Fetch files
        env:
          ROOTLIFT_SSH_KEY: ~/.ssh/rootlift_key
        run: |
          rootlift fetch \
            --host ${{ inputs.host || 'server1.example.com' }} \
            --user deploy \
            --remote-path ${{ inputs.path || '/var/log/secure' }} \
            --local-path ./fetched/ \
            --checksum sha256 \
            --log-format json \
            --log-file fetch.log

      - name: Upload artifacts
        uses: actions/upload-artifact@v4
        with:
          name: fetched-files
          path: ./fetched/

      - name: Upload logs
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: fetch-logs
          path: fetch.log
```

### 14.2 GitLab CI

```yaml
# .gitlab-ci.yml
stages:
  - fetch
  - process

variables:
  ROOTLIFT_LOG_FORMAT: json

fetch-logs:
  stage: fetch
  image: python:3.11-slim

  before_script:
    - pip install rootlift
    - mkdir -p ~/.ssh
    - echo "$SSH_PRIVATE_KEY" > ~/.ssh/rootlift_key
    - chmod 600 ~/.ssh/rootlift_key
    - echo "$SSH_KNOWN_HOSTS" > ~/.ssh/known_hosts

  script:
    - |
      rootlift fetch \
        --config ci-config.yaml \
        --parallel-hosts 5 \
        --log-file fetch.log

  artifacts:
    paths:
      - fetched/
      - fetch.log
    expire_in: 1 week
    when: always

  rules:
    - if: $CI_PIPELINE_SOURCE == "schedule"
    - if: $CI_PIPELINE_SOURCE == "web"

process-logs:
  stage: process
  needs: [fetch-logs]
  script:
    - ./scripts/analyze-logs.sh fetched/
```

### 14.3 Jenkins Pipeline

```groovy
// Jenkinsfile
pipeline {
    agent any

    environment {
        SSH_KEY = credentials('rootlift-ssh-key')
        ROOTLIFT_LOG_FORMAT = 'json'
    }

    parameters {
        string(name: 'TARGET_HOST', defaultValue: 'server1.example.com')
        string(name: 'REMOTE_PATH', defaultValue: '/var/log/secure')
    }

    stages {
        stage('Setup') {
            steps {
                sh '''
                    python -m venv venv
                    . venv/bin/activate
                    pip install rootlift
                '''
            }
        }

        stage('Fetch') {
            steps {
                sh '''
                    . venv/bin/activate

                    mkdir -p ~/.ssh
                    cp $SSH_KEY ~/.ssh/rootlift_key
                    chmod 600 ~/.ssh/rootlift_key

                    rootlift fetch \
                        --host ${TARGET_HOST} \
                        --user deploy \
                        --key ~/.ssh/rootlift_key \
                        --remote-path ${REMOTE_PATH} \
                        --local-path ./fetched/ \
                        --checksum sha256
                '''
            }
        }
    }

    post {
        always {
            archiveArtifacts artifacts: 'fetched/**/*', allowEmptyArchive: true
        }
        failure {
            emailext (
                subject: "RootLift Fetch Failed: ${env.JOB_NAME}",
                body: "Check console output at ${env.BUILD_URL}",
                recipientProviders: [requestor()]
            )
        }
    }
}
```

### 14.4 Docker Usage for CI

```dockerfile
# Dockerfile
FROM python:3.11-slim

RUN apt-get update && apt-get install -y \
    openssh-client \
    rsync \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir rootlift

ENTRYPOINT ["rootlift"]
```

**Docker Compose for local testing:**

```yaml
# docker-compose.yml
version: '3.8'

services:
  rootlift:
    build: .
    volumes:
      - ./config:/config:ro
      - ./output:/output
      - ~/.ssh/rootlift_key:/root/.ssh/id_rsa:ro
      - ~/.ssh/known_hosts:/root/.ssh/known_hosts:ro
    environment:
      - ROOTLIFT_LOG_FORMAT=json
    command: >
      fetch
      --config /config/jobs.yaml
      --local-path /output/
```

**Usage:**

```bash
# Build and run
docker-compose run rootlift fetch --host server1 -r /var/log/secure

# Or with docker directly
docker run --rm \
  -v ~/.ssh/rootlift_key:/root/.ssh/id_rsa:ro \
  -v $(pwd)/output:/output \
  rootlift:latest \
  fetch --host server1.example.com --user deploy \
  --remote-path /var/log/secure --local-path /output/
```

---

## 15. n8n Integration

### 15.1 Execute Command Node

```json
{
  "nodes": [
    {
      "name": "Fetch Remote File",
      "type": "n8n-nodes-base.executeCommand",
      "parameters": {
        "command": "rootlift fetch --host {{ $json.host }} --user deploy --remote-path {{ $json.path }} --local-path /data/fetched/{{ $json.filename }} --log-format json --quiet"
      },
      "position": [450, 300]
    }
  ]
}
```

### 15.2 Complete n8n Workflow Example

```json
{
  "name": "Server Log Collection",
  "nodes": [
    {
      "name": "Schedule Trigger",
      "type": "n8n-nodes-base.scheduleTrigger",
      "parameters": {
        "rule": {
          "interval": [{ "field": "hours", "hoursInterval": 6 }]
        }
      },
      "position": [250, 300]
    },
    {
      "name": "Define Servers",
      "type": "n8n-nodes-base.set",
      "parameters": {
        "values": {
          "string": [
            {
              "name": "servers",
              "value": "server1.example.com,server2.example.com,server3.example.com"
            }
          ]
        }
      },
      "position": [450, 300]
    },
    {
      "name": "Split Servers",
      "type": "n8n-nodes-base.splitInBatches",
      "parameters": {
        "batchSize": 1,
        "options": {
          "splitIntoItems": true
        }
      },
      "position": [650, 300]
    },
    {
      "name": "Fetch Logs",
      "type": "n8n-nodes-base.executeCommand",
      "parameters": {
        "command": "rootlift fetch --host {{ $json.value }} --user deploy --key /secrets/ssh_key --remote-path /var/log/secure --local-path /data/logs/{{ $json.value }}_secure.log --checksum sha256 --log-format json --quiet 2>&1 || echo '{\"error\": true, \"host\": \"{{ $json.value }}\"}'"
      },
      "position": [850, 300]
    },
    {
      "name": "Parse Result",
      "type": "n8n-nodes-base.code",
      "parameters": {
        "jsCode": "const output = $input.first().json.stdout;\ntry {\n  return [{ json: JSON.parse(output) }];\n} catch (e) {\n  return [{ json: { error: true, raw: output } }];\n}"
      },
      "position": [1050, 300]
    },
    {
      "name": "Check for Errors",
      "type": "n8n-nodes-base.if",
      "parameters": {
        "conditions": {
          "boolean": [
            {
              "value1": "={{ $json.error }}",
              "value2": true
            }
          ]
        }
      },
      "position": [1250, 300]
    },
    {
      "name": "Send Alert",
      "type": "n8n-nodes-base.slack",
      "parameters": {
        "channel": "#alerts",
        "text": "RootLift failed to fetch logs from {{ $json.host }}: {{ $json.message }}"
      },
      "position": [1450, 200]
    },
    {
      "name": "Log Success",
      "type": "n8n-nodes-base.set",
      "parameters": {
        "values": {
          "string": [
            {
              "name": "status",
              "value": "success"
            }
          ]
        }
      },
      "position": [1450, 400]
    }
  ],
  "connections": {
    "Schedule Trigger": {
      "main": [[{ "node": "Define Servers", "type": "main", "index": 0 }]]
    },
    "Define Servers": {
      "main": [[{ "node": "Split Servers", "type": "main", "index": 0 }]]
    },
    "Split Servers": {
      "main": [[{ "node": "Fetch Logs", "type": "main", "index": 0 }]]
    },
    "Fetch Logs": {
      "main": [[{ "node": "Parse Result", "type": "main", "index": 0 }]]
    },
    "Parse Result": {
      "main": [[{ "node": "Check for Errors", "type": "main", "index": 0 }]]
    },
    "Check for Errors": {
      "main": [
        [{ "node": "Send Alert", "type": "main", "index": 0 }],
        [{ "node": "Log Success", "type": "main", "index": 0 }]
      ]
    }
  }
}
```

### 15.3 n8n with Webhook Notifications

```yaml
# rootlift config for n8n integration
version: "1"

defaults:
  user: deploy
  key: /secrets/ssh_key
  log_format: json

jobs:
  fetch-all-logs:
    hosts:
      - server1.example.com
      - server2.example.com
    remote_path: /var/log/secure
    local_path: /data/logs/{host}_secure.log

notifications:
  on_complete:
    url: http://n8n:5678/webhook/rootlift-complete
    headers:
      Authorization: Bearer ${N8N_WEBHOOK_TOKEN}
```

---

## 16. Packaging and Deployment

### 16.1 Project Structure

```
rootlift/
├── pyproject.toml
├── setup.py
├── requirements.txt
├── requirements-dev.txt
├── README.md
├── LICENSE
├── CHANGELOG.md
├── Dockerfile
├── docker-compose.yml
├── .github/
│   └── workflows/
│       ├── ci.yml
│       ├── release.yml
│       └── build-binary.yml
├── src/
│   └── rootlift/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli/
│       │   ├── __init__.py
│       │   ├── main.py
│       │   ├── fetch.py
│       │   └── test.py
│       ├── config/
│       │   ├── __init__.py
│       │   ├── loader.py
│       │   ├── schema.py
│       │   └── merger.py
│       ├── backends/
│       │   ├── __init__.py
│       │   ├── base.py
│       │   ├── paramiko_backend.py
│       │   └── rsync_backend.py
│       ├── transfer/
│       │   ├── __init__.py
│       │   ├── engine.py
│       │   ├── checksum.py
│       │   └── progress.py
│       ├── ssh/
│       │   ├── __init__.py
│       │   ├── connection.py
│       │   └── hostkeys.py
│       ├── retry/
│       │   ├── __init__.py
│       │   └── handler.py
│       ├── logging/
│       │   ├── __init__.py
│       │   ├── formatters.py
│       │   └── handlers.py
│       ├── notifications/
│       │   ├── __init__.py
│       │   └── webhook.py
│       └── utils/
│           ├── __init__.py
│           └── helpers.py
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── unit/
│   │   └── ...
│   └── integration/
│       └── ...
└── docs/
    ├── index.md
    ├── installation.md
    ├── configuration.md
    └── security.md
```

### 16.2 requirements.txt

```
# Core dependencies
paramiko>=3.4.0
PyYAML>=6.0.1
click>=8.1.7
rich>=13.7.0
httpx>=0.27.0

# Validation
jsonschema>=4.21.0

# Typing (runtime)
typing-extensions>=4.9.0
```

### 16.3 requirements-dev.txt

```
# Testing
pytest>=8.0.0
pytest-cov>=4.1.0
pytest-asyncio>=0.23.0
pytest-mock>=3.12.0

# Linting
ruff>=0.2.0
mypy>=1.8.0

# Building
build>=1.0.0
twine>=5.0.0
pyinstaller>=6.3.0

# Documentation
mkdocs>=1.5.0
mkdocs-material>=9.5.0
```

### 16.4 PyInstaller Build (Windows Binary)

```python
# rootlift.spec
# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ['src/rootlift/__main__.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('src/rootlift/config/schema.json', 'rootlift/config'),
    ],
    hiddenimports=[
        'paramiko',
        'nacl',
        'bcrypt',
        'cryptography',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='rootlift',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='assets/icon.ico',
)
```

**Build commands:**

```bash
# Install PyInstaller
pip install pyinstaller

# Build one-file executable
pyinstaller --onefile --name rootlift src/rootlift/__main__.py

# Or use spec file
pyinstaller rootlift.spec

# Output: dist/rootlift.exe (Windows) or dist/rootlift (Linux)
```

### 16.5 GitHub Actions Release Workflow

```yaml
# .github/workflows/release.yml
name: Release

on:
  push:
    tags:
      - 'v*'

jobs:
  build-binaries:
    strategy:
      matrix:
        include:
          - os: windows-latest
            artifact: rootlift-windows-amd64.exe
          - os: ubuntu-latest
            artifact: rootlift-linux-amd64
          - os: macos-latest
            artifact: rootlift-darwin-amd64

    runs-on: ${{ matrix.os }}

    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install dependencies
        run: |
          pip install -r requirements.txt
          pip install pyinstaller

      - name: Build binary
        run: pyinstaller --onefile --name rootlift src/rootlift/__main__.py

      - name: Rename artifact
        shell: bash
        run: |
          if [ "${{ matrix.os }}" = "windows-latest" ]; then
            mv dist/rootlift.exe dist/${{ matrix.artifact }}
          else
            mv dist/rootlift dist/${{ matrix.artifact }}
          fi

      - name: Upload artifact
        uses: actions/upload-artifact@v4
        with:
          name: ${{ matrix.artifact }}
          path: dist/${{ matrix.artifact }}

  publish-pypi:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Build package
        run: |
          pip install build
          python -m build

      - name: Publish to PyPI
        uses: pypa/gh-action-pypi-publish@release/v1
        with:
          password: ${{ secrets.PYPI_API_TOKEN }}

  create-release:
    needs: [build-binaries, publish-pypi]
    runs-on: ubuntu-latest
    steps:
      - name: Download all artifacts
        uses: actions/download-artifact@v4

      - name: Create Release
        uses: softprops/action-gh-release@v1
        with:
          files: |
            rootlift-windows-amd64.exe/rootlift-windows-amd64.exe
            rootlift-linux-amd64/rootlift-linux-amd64
            rootlift-darwin-amd64/rootlift-darwin-amd64
          generate_release_notes: true
```

---

## 17. Operational Limitations

### 17.1 Known Limitations

| Limitation | Backend | Workaround |
|------------|---------|------------|
| No partial resume | Paramiko | Use rsync backend on Linux/macOS |
| High memory for large files | Paramiko | Set `--bandwidth-limit` to throttle |
| No Windows rsync | Rsync | Paramiko is auto-selected |
| Symbolic links | Paramiko | Resolved on remote, copied as files |
| Special files (devices, sockets) | Both | Skipped with warning |
| Files > 4GB | Paramiko (32-bit) | Use 64-bit Python |

### 17.2 Performance Characteristics

| Scenario | Expected Throughput | Notes |
|----------|---------------------|-------|
| Single file < 10MB | 2-5 MB/s | Limited by SSH overhead |
| Single file 10MB-1GB | 5-20 MB/s | Network-bound |
| Directory with many small files | 0.5-2 MB/s | Per-file overhead |
| Rsync delta sync (few changes) | 50-100 MB/s effective | Only changed bytes transfer |

### 17.3 Security Considerations

| Risk | Severity | Mitigation |
|------|----------|------------|
| SSH key exposure in process list | Medium | Use env vars or config file |
| Broad sudo permissions | High | Whitelist specific commands |
| Host key verification disabled | Critical | Never disable in production |
| Webhook tokens in config | Medium | Use environment variables |
| Transferred files readable | Medium | Set proper local umask |

### 17.4 Platform-Specific Notes

**Windows:**
- Requires Python 3.9+ (for proper path handling)
- Antivirus may slow down file writes
- Use forward slashes in paths (handled automatically)
- PowerShell recommended over cmd.exe

**Linux/macOS:**
- Rsync must be installed (`apt install rsync` / `brew install rsync`)
- SSH agent recommended for key management
- Check ulimit for many parallel connections

---

## 18. Runtime Behavior

### 18.1 Graceful Shutdown

RootLift корректно обрабатывает сигналы завершения для безопасного прерывания операций.

#### Signal Handling

| Signal | Action | Description |
|--------|--------|-------------|
| `SIGINT` (Ctrl+C) | Graceful stop | Завершить текущий transfer, не начинать новые |
| `SIGTERM` | Graceful stop | То же, что SIGINT |
| `SIGKILL` | Immediate | Немедленное завершение (не перехватывается) |
| `SIGHUP` | Reload config | Перечитать конфигурацию (daemon mode) |

#### Shutdown Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                    Graceful Shutdown Flow                        │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Signal Received (SIGINT/SIGTERM)                               │
│         │                                                        │
│         ▼                                                        │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │ 1. Set shutdown flag                                     │    │
│  │    • No new jobs will be started                        │    │
│  │    • Pending jobs marked as "cancelled"                 │    │
│  └─────────────────────────────────────────────────────────┘    │
│         │                                                        │
│         ▼                                                        │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │ 2. Wait for in-progress transfers (with timeout)        │    │
│  │    • Default: 30 seconds grace period                   │    │
│  │    • Configurable: --shutdown-timeout                   │    │
│  └─────────────────────────────────────────────────────────┘    │
│         │                                                        │
│         ▼                                                        │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │ 3. Cleanup                                               │    │
│  │    • Close SSH connections                              │    │
│  │    • Delete incomplete temp files                       │    │
│  │    • Flush logs                                         │    │
│  └─────────────────────────────────────────────────────────┘    │
│         │                                                        │
│         ▼                                                        │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │ 4. Exit with appropriate code                           │    │
│  │    • 0: All completed jobs successful                   │    │
│  │    • 130: Interrupted (SIGINT)                          │    │
│  │    • 143: Terminated (SIGTERM)                          │    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

#### Partial Transfer Handling

```yaml
# Config option for handling interrupted transfers
runtime:
  on_interrupt:
    # What to do with partially downloaded files
    partial_files: delete    # delete | keep | rename

    # If rename, pattern for naming
    partial_suffix: ".partial"

    # Generate resume manifest for later continuation
    generate_resume_manifest: true
    resume_manifest_path: ./.rootlift-resume.yaml
```

**Resume Manifest Example:**
```yaml
# .rootlift-resume.yaml (auto-generated on interrupt)
interrupted_at: "2026-01-17T10:30:45Z"
jobs:
  - job: backup-configs
    host: server1.example.com
    remote_path: /var/log/large.log
    local_path: ./logs/large.log.partial
    bytes_transferred: 52428800
    bytes_total: 104857600
    checksum_partial: sha256:abc123...
    resumable: true  # Only for rsync backend

  - job: backup-configs
    host: server2.example.com
    status: pending  # Was not started
```

**Resume Command:**
```bash
# Resume interrupted session
rootlift fetch --resume ./.rootlift-resume.yaml
```

### 18.2 File Locking

Предотвращение конфликтов при параллельном доступе к файлам.

#### Lock Mechanisms

```
┌─────────────────────────────────────────────────────────────────┐
│                    File Locking Strategy                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Local File Locking:                                            │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │ • Lock file: <target>.rootlift.lock                     │    │
│  │ • Contains: PID, start time, job name                   │    │
│  │ • Acquired before writing, released after               │    │
│  │ • Stale lock detection (process not running)            │    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                  │
│  Behavior on Lock Conflict:                                     │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │ --on-lock-conflict=wait (default)                       │    │
│  │   └─▶ Wait up to --lock-timeout seconds                 │    │
│  │                                                          │    │
│  │ --on-lock-conflict=fail                                 │    │
│  │   └─▶ Immediately fail with exit code 10               │    │
│  │                                                          │    │
│  │ --on-lock-conflict=skip                                 │    │
│  │   └─▶ Skip this file, continue with others             │    │
│  │                                                          │    │
│  │ --on-lock-conflict=force                                │    │
│  │   └─▶ Break lock and proceed (dangerous)               │    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

#### Lock File Format

```json
{
  "pid": 12345,
  "hostname": "workstation.local",
  "started_at": "2026-01-17T10:30:00Z",
  "job_name": "backup-configs",
  "remote_path": "/var/log/secure",
  "rootlift_version": "1.0.0"
}
```

#### Configuration

```yaml
# rootlift.yaml
runtime:
  locking:
    enabled: true
    lock_timeout: 300        # Seconds to wait for lock
    stale_threshold: 3600    # Consider lock stale after 1 hour
    on_conflict: wait        # wait | fail | skip | force
```

### 18.3 Idempotency

Гарантии безопасного повторного выполнения.

#### Idempotency Guarantees

```
┌─────────────────────────────────────────────────────────────────┐
│                    Idempotency Behavior                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Scenario: Same job executed twice                              │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │ Default Behavior (--if-exists=overwrite)                │    │
│  │                                                          │    │
│  │ • File exists locally → Overwrite with fresh download   │    │
│  │ • Safe: Always gets latest version                      │    │
│  │ • Cost: Full re-download even if unchanged              │    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │ Skip Mode (--if-exists=skip)                            │    │
│  │                                                          │    │
│  │ • File exists locally → Skip download                   │    │
│  │ • Fast: No redundant downloads                          │    │
│  │ • Risk: May have stale local copy                       │    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │ Checksum Mode (--if-exists=checksum)                    │    │
│  │                                                          │    │
│  │ • Compute remote checksum                               │    │
│  │ • Compare with local file                               │    │
│  │ • Download only if different                            │    │
│  │ • Best: Smart, avoids redundant transfers               │    │
│  │ • Cost: Extra SSH command for remote checksum           │    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │ Timestamp Mode (--if-exists=newer)                      │    │
│  │                                                          │    │
│  │ • Compare remote mtime with local mtime                 │    │
│  │ • Download only if remote is newer                      │    │
│  │ • Fast check, no content comparison                     │    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │ Backup Mode (--if-exists=backup)                        │    │
│  │                                                          │    │
│  │ • Rename existing: file.log → file.log.bak.20260117    │    │
│  │ • Then download fresh copy                              │    │
│  │ • Safe: Keeps history                                   │    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

#### Configuration

```yaml
# rootlift.yaml
runtime:
  idempotency:
    if_exists: checksum      # overwrite | skip | checksum | newer | backup
    backup_suffix: ".bak.{datetime}"
    max_backups: 5           # Keep only last 5 backups
```

### 18.4 Disk Space Management

Проверка и управление дисковым пространством перед скачиванием.

#### Pre-Flight Checks

```
┌─────────────────────────────────────────────────────────────────┐
│                   Disk Space Pre-Flight Check                    │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Before starting transfer:                                      │
│                                                                  │
│  1. Query remote file/directory size                            │
│     └─▶ sudo du -sb /path/to/file                              │
│                                                                  │
│  2. Check local available space                                 │
│     └─▶ Compare with required + safety margin                  │
│                                                                  │
│  3. Decision:                                                   │
│     ├─▶ Enough space → Proceed                                 │
│     ├─▶ Low space warning → Log warning, proceed               │
│     └─▶ Insufficient → Fail with clear error                   │
│                                                                  │
│  Safety Margins:                                                │
│  • Default: 10% extra or 100MB minimum                         │
│  • Configurable via --disk-margin                              │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

#### Configuration

```yaml
# rootlift.yaml
runtime:
  disk_space:
    check_before_transfer: true
    safety_margin_percent: 10
    safety_margin_min: 100MB
    warn_threshold: 1GB        # Warn if less than this remains
    fail_threshold: 100MB      # Fail if less than this remains

    # Action when space is low
    on_low_space: fail         # fail | warn | skip
```

#### CLI Options

```bash
# Skip disk space check (dangerous)
rootlift fetch --no-disk-check ...

# Custom margin
rootlift fetch --disk-margin=20% ...

# Check only, don't download
rootlift fetch --dry-run --check-disk ...
```

### 18.5 Rate Limiting

Контроль нагрузки на серверы и сеть.

```yaml
# rootlift.yaml
runtime:
  rate_limiting:
    # Bandwidth limiting (existing)
    bandwidth_limit: 10MB/s

    # Connection rate limiting
    max_new_connections_per_minute: 30
    max_concurrent_connections_per_host: 3
    max_concurrent_connections_total: 20

    # Request rate limiting
    max_requests_per_host_per_minute: 60

    # Backoff on server errors
    backoff_on_5xx: true
    backoff_multiplier: 2
```

---

## 19. Testing Strategy

### 19.1 Test Pyramid

```
┌─────────────────────────────────────────────────────────────────┐
│                       Test Pyramid                               │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│                         ▲                                        │
│                        ╱ ╲                                       │
│                       ╱   ╲        E2E Tests                     │
│                      ╱ E2E ╲       • Real SSH servers            │
│                     ╱───────╲      • Docker test environment     │
│                    ╱         ╲     • ~10 tests, slow             │
│                   ╱Integration╲                                  │
│                  ╱─────────────╲   Integration Tests             │
│                 ╱               ╲  • Mocked SSH (paramiko)       │
│                ╱                 ╲ • File system tests           │
│               ╱    Unit Tests     ╲• ~100 tests, medium          │
│              ╱─────────────────────╲                             │
│             ╱                       ╲ Unit Tests                 │
│            ╱                         ╲• Pure functions           │
│           ╱      Fast, Isolated       ╲• Config parsing          │
│          ╱─────────────────────────────╲• ~500 tests, fast       │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 19.2 Unit Tests

#### Coverage Areas

| Component | Test Focus |
|-----------|------------|
| Config Loader | YAML parsing, schema validation, env expansion |
| Config Merger | Precedence rules, override logic |
| Placeholder Parser | `{env:}`, `{cli:}`, `{file:}` syntax |
| Path Resolver | Static/dynamic path resolution, selectors |
| Retry Handler | Backoff calculation, retry decisions |
| Error Classifier | Error type detection, retryable vs fatal |
| CLI Parser | Argument parsing, validation |
| Progress Reporter | Output formatting |

#### Example Unit Test Structure

```python
# tests/unit/test_config_loader.py

class TestConfigLoader:
    def test_load_valid_yaml(self):
        """Valid YAML config loads without errors"""

    def test_load_invalid_yaml_syntax(self):
        """Invalid YAML raises ConfigSyntaxError"""

    def test_env_variable_expansion(self):
        """${VAR} syntax expands correctly"""

    def test_env_variable_with_default(self):
        """${VAR:-default} uses default when VAR not set"""

    def test_required_env_variable_missing(self):
        """${VAR!} raises error when VAR not set"""


class TestPlaceholderParser:
    def test_cli_placeholder(self):
        """{cli:name} extracts name correctly"""

    def test_env_placeholder(self):
        """{env:NAME} extracts NAME correctly"""

    def test_nested_placeholder(self):
        """{cli:x|{env:Y|default}} resolves correctly"""

    def test_invalid_placeholder_syntax(self):
        """Malformed placeholder raises ParseError"""
```

### 19.3 Integration Tests

#### SSH Mocking Strategy

```python
# tests/integration/conftest.py

import pytest
from unittest.mock import MagicMock, patch

@pytest.fixture
def mock_ssh_client():
    """Mock Paramiko SSH client for testing"""
    with patch('paramiko.SSHClient') as mock:
        client = MagicMock()
        mock.return_value = client

        # Configure mock behaviors
        stdin = MagicMock()
        stdout = MagicMock()
        stderr = MagicMock()

        # Simulate successful command
        stdout.read.return_value = b"file content here"
        stdout.channel.recv_exit_status.return_value = 0
        stderr.read.return_value = b""

        client.exec_command.return_value = (stdin, stdout, stderr)

        yield client


@pytest.fixture
def mock_sftp():
    """Mock SFTP for file operations"""
    with patch('paramiko.SFTPClient.from_transport') as mock:
        sftp = MagicMock()
        mock.return_value = sftp
        yield sftp
```

#### Integration Test Scenarios

```python
# tests/integration/test_transfer.py

class TestParamikoBackend:
    def test_single_file_download(self, mock_ssh_client):
        """Downloads single file via sudo cat"""

    def test_directory_download_tar(self, mock_ssh_client):
        """Downloads directory via sudo tar"""

    def test_connection_failure_retry(self, mock_ssh_client):
        """Retries on connection failure"""

    def test_auth_failure_no_retry(self, mock_ssh_client):
        """Does not retry on auth failure"""

    def test_checksum_verification(self, mock_ssh_client):
        """Verifies checksum after download"""

    def test_checksum_mismatch_retry(self, mock_ssh_client):
        """Retries on checksum mismatch"""


class TestCredentialResolution:
    def test_cli_placeholder_resolution(self):
        """Resolves {cli:name} from --arg:name=value"""

    def test_env_placeholder_resolution(self):
        """Resolves {env:NAME} from environment"""

    def test_file_placeholder_resolution(self, tmp_path):
        """Resolves {file:/path} by reading file"""

    def test_fallback_chain(self):
        """Falls through {cli:x|{env:Y|default}} correctly"""
```

### 19.4 End-to-End Tests

#### Docker Test Environment

```yaml
# tests/e2e/docker-compose.yml
version: '3.8'

services:
  # SSH server for testing
  ssh-server:
    build:
      context: ./docker
      dockerfile: Dockerfile.sshd
    volumes:
      - ./fixtures/remote:/data:ro
    ports:
      - "2222:22"
    environment:
      - SSH_USER=testuser
      - SSH_AUTHORIZED_KEYS_FILE=/keys/authorized_keys

  # Test runner
  test-runner:
    build:
      context: ../..
      dockerfile: tests/e2e/Dockerfile.test
    depends_on:
      - ssh-server
    volumes:
      - ./results:/results
    environment:
      - TEST_SSH_HOST=ssh-server
      - TEST_SSH_PORT=22
      - TEST_SSH_USER=testuser
```

```dockerfile
# tests/e2e/docker/Dockerfile.sshd
FROM alpine:3.19

RUN apk add --no-cache openssh-server sudo rsync

# Create test user with sudo
RUN adduser -D testuser && \
    echo "testuser ALL=(ALL) NOPASSWD: ALL" >> /etc/sudoers

# Create test files with root ownership
RUN mkdir -p /data/logs /data/configs && \
    echo "secret log content" > /data/logs/secure.log && \
    echo "config content" > /data/configs/app.conf && \
    chown -R root:root /data && \
    chmod 600 /data/logs/secure.log

COPY entrypoint.sh /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]
```

#### E2E Test Scenarios

```python
# tests/e2e/test_full_workflow.py

@pytest.mark.e2e
class TestFullWorkflow:
    def test_single_file_root_owned(self, ssh_server):
        """Download root-owned file via sudo"""
        result = run_rootlift([
            'fetch',
            '--host', ssh_server.host,
            '--port', str(ssh_server.port),
            '--user', 'testuser',
            '--key', ssh_server.key_path,
            '--remote-path', '/data/logs/secure.log',
            '--local-path', './output/secure.log',
        ])
        assert result.exit_code == 0
        assert Path('./output/secure.log').read_text() == "secret log content"

    def test_directory_download(self, ssh_server):
        """Download entire directory"""

    def test_dynamic_path_latest(self, ssh_server):
        """Download latest file using dynamic selector"""

    def test_multiple_hosts_parallel(self, ssh_servers):
        """Download from multiple hosts in parallel"""

    def test_retry_on_network_failure(self, ssh_server, network_chaos):
        """Retries when network is flaky"""

    def test_graceful_shutdown(self, ssh_server):
        """Handles SIGINT gracefully"""
```

### 19.5 Test Configuration

```ini
# pytest.ini
[pytest]
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*

markers =
    unit: Unit tests (fast, no I/O)
    integration: Integration tests (may use mocks)
    e2e: End-to-end tests (require Docker)
    slow: Slow tests (>1s)

addopts =
    --strict-markers
    -v
    --tb=short

# Coverage settings
[coverage:run]
source = src/rootlift
branch = True
omit =
    */tests/*
    */__main__.py

[coverage:report]
exclude_lines =
    pragma: no cover
    raise NotImplementedError
    if TYPE_CHECKING:
fail_under = 80
```

#### Running Tests

```bash
# Run all unit tests
pytest tests/unit -v

# Run with coverage
pytest tests/unit --cov=rootlift --cov-report=html

# Run integration tests
pytest tests/integration -v

# Run E2E tests (requires Docker)
docker-compose -f tests/e2e/docker-compose.yml up -d
pytest tests/e2e -v --e2e
docker-compose -f tests/e2e/docker-compose.yml down

# Run specific test
pytest tests/unit/test_config_loader.py::TestConfigLoader::test_load_valid_yaml

# Run marked tests
pytest -m "not slow"
```

### 19.6 CI Test Pipeline

```yaml
# .github/workflows/test.yml
name: Tests

on: [push, pull_request]

jobs:
  unit-tests:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: ['3.9', '3.10', '3.11', '3.12']

    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python-version }}

      - name: Install dependencies
        run: |
          pip install -e ".[dev]"

      - name: Run unit tests
        run: pytest tests/unit -v --cov=rootlift

      - name: Upload coverage
        uses: codecov/codecov-action@v3

  integration-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install dependencies
        run: pip install -e ".[dev]"

      - name: Run integration tests
        run: pytest tests/integration -v

  e2e-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Start test environment
        run: docker-compose -f tests/e2e/docker-compose.yml up -d

      - name: Wait for SSH server
        run: sleep 5

      - name: Run E2E tests
        run: |
          pip install -e ".[dev]"
          pytest tests/e2e -v

      - name: Cleanup
        if: always()
        run: docker-compose -f tests/e2e/docker-compose.yml down
```

---

## 20. Troubleshooting Guide

### 20.1 Common Errors and Solutions

#### Connection Errors

```
┌─────────────────────────────────────────────────────────────────┐
│ ERROR: ConnectionRefused                                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│ Message:                                                         │
│   Connection to server1.example.com:22 refused                  │
│                                                                  │
│ Possible Causes:                                                │
│   • SSH server not running                                      │
│   • Firewall blocking port 22                                   │
│   • Wrong hostname or IP                                        │
│   • Server is down                                              │
│                                                                  │
│ Diagnostic Commands:                                            │
│   # Check if port is open                                       │
│   nc -zv server1.example.com 22                                 │
│                                                                  │
│   # Check DNS resolution                                        │
│   nslookup server1.example.com                                  │
│                                                                  │
│   # Check if SSH is running (on server)                         │
│   systemctl status sshd                                         │
│                                                                  │
│ Solutions:                                                       │
│   1. Verify hostname/IP is correct                              │
│   2. Check firewall rules                                       │
│   3. Ensure SSH service is running                              │
│   4. Try connecting manually: ssh user@server1.example.com      │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

```
┌─────────────────────────────────────────────────────────────────┐
│ ERROR: HostKeyMismatch                                           │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│ Message:                                                         │
│   Host key for server1.example.com has changed!                 │
│   This could indicate a man-in-the-middle attack.               │
│                                                                  │
│ Possible Causes:                                                │
│   • Server was reinstalled                                      │
│   • Server's SSH keys were regenerated                          │
│   • Actual MITM attack (rare but serious)                       │
│   • IP address reassigned to different server                   │
│                                                                  │
│ Solutions:                                                       │
│   # If server change is expected, remove old key:               │
│   ssh-keygen -R server1.example.com                             │
│                                                                  │
│   # Then reconnect to accept new key:                           │
│   ssh user@server1.example.com                                  │
│                                                                  │
│ ⚠️  WARNING: Only do this if you're SURE the server changed     │
│   legitimately. If unsure, contact server administrator.        │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

#### Authentication Errors

```
┌─────────────────────────────────────────────────────────────────┐
│ ERROR: AuthenticationFailed                                      │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│ Message:                                                         │
│   SSH authentication failed for user 'deploy'                   │
│                                                                  │
│ Possible Causes:                                                │
│   • SSH key not authorized on server                            │
│   • Wrong username                                              │
│   • Key file permissions too open                               │
│   • Wrong key file specified                                    │
│   • Key passphrase required but not provided                    │
│                                                                  │
│ Diagnostic Commands:                                            │
│   # Test SSH manually with verbose output                       │
│   ssh -vvv -i ~/.ssh/mykey user@server                         │
│                                                                  │
│   # Check key file permissions                                  │
│   ls -la ~/.ssh/mykey                                          │
│   # Should be: -rw------- (600)                                │
│                                                                  │
│   # Check authorized_keys on server                             │
│   cat ~/.ssh/authorized_keys                                   │
│                                                                  │
│ Solutions:                                                       │
│   1. Fix key permissions: chmod 600 ~/.ssh/mykey               │
│   2. Add public key to server's authorized_keys                │
│   3. Verify username is correct                                 │
│   4. Provide passphrase if key is encrypted                    │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

#### Permission Errors

```
┌─────────────────────────────────────────────────────────────────┐
│ ERROR: SudoPasswordRequired                                      │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│ Message:                                                         │
│   sudo: a password is required                                  │
│                                                                  │
│ Cause:                                                           │
│   User does not have NOPASSWD sudo access                       │
│                                                                  │
│ Solution:                                                        │
│   Add to /etc/sudoers.d/rootlift on the server:                │
│                                                                  │
│   # Allow specific commands without password                    │
│   deploy ALL=(root) NOPASSWD: /bin/cat /var/log/*              │
│   deploy ALL=(root) NOPASSWD: /bin/tar -czf - /var/log/*       │
│   deploy ALL=(root) NOPASSWD: /usr/bin/rsync --server *        │
│                                                                  │
│   # Test with:                                                  │
│   sudo -n cat /var/log/secure                                  │
│   # Should work without password prompt                         │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

```
┌─────────────────────────────────────────────────────────────────┐
│ ERROR: SudoNotAllowed                                            │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│ Message:                                                         │
│   sudo: /bin/cat /etc/shadow: command not allowed               │
│                                                                  │
│ Cause:                                                           │
│   Specific command not in sudoers whitelist                     │
│                                                                  │
│ Solution:                                                        │
│   Expand sudoers to include required path:                      │
│                                                                  │
│   deploy ALL=(root) NOPASSWD: /bin/cat /etc/shadow             │
│                                                                  │
│   Or use wildcard (less secure):                                │
│   deploy ALL=(root) NOPASSWD: /bin/cat *                       │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

#### Transfer Errors

```
┌─────────────────────────────────────────────────────────────────┐
│ ERROR: ChecksumMismatch                                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│ Message:                                                         │
│   Checksum verification failed                                  │
│   Expected: sha256:abc123...                                    │
│   Got:      sha256:def456...                                    │
│                                                                  │
│ Possible Causes:                                                │
│   • File changed during transfer                                │
│   • Network corruption                                          │
│   • Disk corruption                                             │
│                                                                  │
│ Solutions:                                                       │
│   1. Retry the transfer (automatic with default settings)       │
│   2. If persists, check disk health on both ends               │
│   3. Try different backend (rsync vs paramiko)                 │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 20.2 Debug Mode

```bash
# Enable maximum verbosity
rootlift fetch --log-level=debug ...

# Save debug log to file
rootlift fetch --log-level=debug --log-file=debug.log ...

# Debug specific components
ROOTLIFT_DEBUG_SSH=1 rootlift fetch ...
ROOTLIFT_DEBUG_TRANSFER=1 rootlift fetch ...
ROOTLIFT_DEBUG_CONFIG=1 rootlift fetch ...
```

### 20.3 Health Check Command

```bash
# Test connectivity and permissions
rootlift test --host server1.example.com --user deploy

# Output:
# ✓ DNS resolution: server1.example.com → 192.168.1.10
# ✓ TCP connection: port 22 open
# ✓ SSH authentication: key accepted
# ✓ Host key: verified (SHA256:abc123...)
# ✓ Sudo access: NOPASSWD configured
# ✓ Test path readable: /var/log/secure
#
# All checks passed. Ready to fetch.
```

### 20.4 Common Mistakes

| Mistake | Symptom | Fix |
|---------|---------|-----|
| Key permissions 644 | Auth fails | `chmod 600 ~/.ssh/key` |
| Wrong username | Auth fails | Check `--user` matches server |
| Missing NOPASSWD | "password required" | Update sudoers |
| Firewall blocks 22 | Connection timeout | Open port or use jump host |
| Key has passphrase | Hangs waiting | Add `--key-passphrase` or use ssh-agent |
| Path doesn't exist | "No such file" | Verify path on server |
| Not root-owned | Works without sudo | Remove sudo requirement if not needed |

---

## 21. Compatibility Matrix

### 21.1 Python Version Support

| Python Version | Support Status | Notes |
|----------------|----------------|-------|
| 3.8 | ❌ Not supported | EOL |
| 3.9 | ✅ Supported | Minimum version |
| 3.10 | ✅ Supported | Recommended |
| 3.11 | ✅ Supported | Recommended |
| 3.12 | ✅ Supported | Latest |
| 3.13+ | ⚠️ Untested | May work |

### 21.2 Operating System Support

#### Client (where RootLift runs)

| OS | Version | Backend | Status |
|----|---------|---------|--------|
| Windows 10 | 1903+ | Paramiko | ✅ Supported |
| Windows 11 | All | Paramiko | ✅ Supported |
| Windows Server | 2019+ | Paramiko | ✅ Supported |
| Ubuntu | 20.04+ | rsync/Paramiko | ✅ Supported |
| Debian | 11+ | rsync/Paramiko | ✅ Supported |
| RHEL/CentOS | 8+ | rsync/Paramiko | ✅ Supported |
| Alpine | 3.16+ | rsync/Paramiko | ✅ Supported |
| macOS | 12+ | rsync/Paramiko | ✅ Supported |
| macOS | 10.15-11 | rsync/Paramiko | ⚠️ Limited |

#### Server (remote Linux machines)

| OS | Version | Status | Notes |
|----|---------|--------|-------|
| Ubuntu | 18.04+ | ✅ Supported | |
| Debian | 10+ | ✅ Supported | |
| RHEL/CentOS | 7+ | ✅ Supported | |
| Amazon Linux | 2+ | ✅ Supported | |
| Alpine | 3.12+ | ✅ Supported | Install bash for some features |
| SUSE | 15+ | ✅ Supported | |
| Arch Linux | Rolling | ⚠️ Untested | Should work |

### 21.3 SSH Server Compatibility

| SSH Server | Version | Status |
|------------|---------|--------|
| OpenSSH | 7.4+ | ✅ Supported |
| OpenSSH | 8.0+ | ✅ Recommended |
| Dropbear | 2020+ | ⚠️ Limited (no rsync) |
| Bitvise | Any | ❌ Not supported |

### 21.4 Dependency Versions

| Dependency | Minimum | Recommended | Notes |
|------------|---------|-------------|-------|
| Paramiko | 3.0.0 | 3.4.0+ | SSH implementation |
| PyYAML | 6.0 | 6.0.1+ | Config parsing |
| Click | 8.0 | 8.1.7+ | CLI framework |
| Rich | 13.0 | 13.7.0+ | Terminal output |
| httpx | 0.25 | 0.27.0+ | Webhooks |

### 21.5 rsync Compatibility

| rsync Version | Protocol | Status |
|---------------|----------|--------|
| 3.1.x | 31 | ✅ Supported |
| 3.2.x | 31 | ✅ Recommended |
| 3.3.x | 32 | ✅ Supported |

**Note:** rsync must be installed on both client and server for rsync backend.

---

## 22. SDK / Library Mode

### 22.1 Overview

RootLift может использоваться как Python библиотека, а не только CLI.

### 22.2 Python API

```python
from rootlift import RootLift, Config, Credential
from rootlift.backends import ParamikoBackend
from rootlift.jobs import FetchJob

# Simple usage
async def main():
    rl = RootLift.from_config("rootlift.yaml")

    # Fetch single file
    result = await rl.fetch(
        host="server1.example.com",
        user="deploy",
        remote_path="/var/log/secure",
        local_path="./secure.log"
    )

    print(f"Downloaded {result.bytes_transferred} bytes")

# Advanced usage with explicit configuration
async def advanced():
    # Create credential
    cred = Credential(
        user="deploy",
        ssh_key_path="~/.ssh/id_ed25519"
    )

    # Create config
    config = Config(
        defaults={
            "timeout": 300,
            "retries": 3,
            "checksum": "sha256"
        }
    )

    # Create client
    rl = RootLift(config=config)

    # Add hosts
    rl.add_host("web1", address="10.0.1.10", credential=cred)
    rl.add_host("web2", address="10.0.1.11", credential=cred)

    # Create job
    job = FetchJob(
        name="backup-logs",
        hosts=["web1", "web2"],
        remote_path="/var/log/nginx/access.log",
        local_path="./logs/{host}/access.log"
    )

    # Execute with progress callback
    async for event in rl.execute(job):
        if event.type == "progress":
            print(f"{event.host}: {event.percent}%")
        elif event.type == "complete":
            print(f"{event.host}: Done, {event.bytes} bytes")
        elif event.type == "error":
            print(f"{event.host}: Error - {event.message}")

# Synchronous wrapper
def sync_example():
    from rootlift import RootLiftSync

    rl = RootLiftSync.from_config("rootlift.yaml")
    result = rl.fetch_sync(
        host="server1",
        remote_path="/var/log/secure",
        local_path="./secure.log"
    )
```

### 22.3 Event-Driven Interface

```python
from rootlift import RootLift
from rootlift.events import EventHandler

class MyHandler(EventHandler):
    def on_job_start(self, job):
        print(f"Starting job: {job.name}")

    def on_transfer_progress(self, host, path, bytes_done, bytes_total):
        percent = (bytes_done / bytes_total) * 100
        print(f"{host}: {percent:.1f}%")

    def on_transfer_complete(self, host, path, result):
        print(f"{host}: Complete, checksum={result.checksum}")

    def on_transfer_error(self, host, path, error):
        print(f"{host}: Error - {error}")

    def on_job_complete(self, job, summary):
        print(f"Job {job.name}: {summary.successful}/{summary.total} succeeded")

# Use handler
rl = RootLift.from_config("rootlift.yaml")
rl.add_handler(MyHandler())
await rl.run_job("backup-all")
```

### 22.4 Custom Backends

```python
from rootlift.backends import BaseBackend, register_backend

@register_backend("custom-sftp")
class CustomSFTPBackend(BaseBackend):
    """Custom SFTP implementation"""

    async def connect(self, host, credential):
        # Custom connection logic
        pass

    async def fetch_file(self, remote_path, local_path):
        # Custom transfer logic
        pass

    async def fetch_directory(self, remote_path, local_path):
        # Custom directory transfer
        pass

    async def get_checksum(self, remote_path, algorithm):
        # Get remote checksum
        pass

    async def disconnect(self):
        # Cleanup
        pass

# Use custom backend
rl = RootLift.from_config("rootlift.yaml")
rl.set_backend("custom-sftp")
```

---

## 23. Plugin System

### 23.1 Plugin Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     Plugin Architecture                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                    RootLift Core                         │    │
│  └─────────────────────────────────────────────────────────┘    │
│         │              │              │              │           │
│         ▼              ▼              ▼              ▼           │
│  ┌───────────┐  ┌───────────┐  ┌───────────┐  ┌───────────┐    │
│  │  Backend  │  │ Credential│  │   Path    │  │   Post    │    │
│  │  Plugins  │  │  Plugins  │  │ Selector  │  │ Processor │    │
│  │           │  │           │  │  Plugins  │  │  Plugins  │    │
│  └───────────┘  └───────────┘  └───────────┘  └───────────┘    │
│       │              │              │              │             │
│  ┌────┴────┐    ┌────┴────┐   ┌────┴────┐   ┌────┴────┐        │
│  │paramiko │    │  vault  │   │ latest  │   │ encrypt │        │
│  │ rsync   │    │ aws-sm  │   │ oldest  │   │ compress│        │
│  │ sftp    │    │ cyberark│   │ pattern │   │ upload  │        │
│  │ custom  │    │ custom  │   │ custom  │   │ notify  │        │
│  └─────────┘    └─────────┘   └─────────┘   └─────────┘        │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 23.2 Plugin Types

| Plugin Type | Purpose | Example |
|-------------|---------|---------|
| **Backend** | Transfer implementation | SFTP, SCP, custom protocols |
| **Credential** | Secret retrieval | CyberArk, 1Password, custom vault |
| **PathSelector** | Dynamic path resolution | Custom date logic, API-based |
| **PostProcessor** | After-download processing | Encrypt, compress, upload to S3 |
| **Notifier** | Alert/notification | Telegram, PagerDuty, custom |

### 23.3 Plugin Development

```python
# my_plugin/backend_sftp.py
from rootlift.plugins import BackendPlugin, hookimpl

class SFTPBackendPlugin(BackendPlugin):
    name = "sftp"

    @hookimpl
    def register_backend(self, registry):
        registry.add("sftp", SFTPBackend)

class SFTPBackend:
    async def fetch_file(self, remote_path, local_path, credential):
        # Implementation
        pass
```

```python
# my_plugin/credential_cyberark.py
from rootlift.plugins import CredentialPlugin, hookimpl

class CyberArkPlugin(CredentialPlugin):
    name = "cyberark"

    @hookimpl
    def register_credential_source(self, registry):
        registry.add("cyberark", CyberArkSource)

class CyberArkSource:
    def __init__(self, config):
        self.vault_url = config["vault_url"]
        self.app_id = config["app_id"]

    async def get_credential(self, name):
        # Fetch from CyberArk
        pass
```

### 23.4 Plugin Configuration

```yaml
# rootlift.yaml
plugins:
  # Built-in plugins (enabled by default)
  builtin:
    - paramiko
    - rsync
    - vault
    - aws-sm

  # External plugins
  external:
    - package: rootlift-plugin-sftp
      config:
        prefer_binary: true

    - package: rootlift-plugin-cyberark
      config:
        vault_url: https://cyberark.example.com
        app_id: RootLift

    - package: rootlift-plugin-s3-upload
      config:
        bucket: my-backups
        region: us-east-1

  # Local plugins (from file)
  local:
    - path: ./plugins/custom_notifier.py
```

### 23.5 Plugin Installation

```bash
# Install from PyPI
pip install rootlift-plugin-sftp
pip install rootlift-plugin-cyberark

# Install from Git
pip install git+https://github.com/example/rootlift-plugin-custom.git

# List installed plugins
rootlift plugins list

# Plugin info
rootlift plugins info sftp
```

---

## 24. Configuration Migration

### 24.1 Version Compatibility

| Config Version | RootLift Version | Status |
|----------------|------------------|--------|
| v1 | 1.0.x - 1.x | Current |
| v2 | 2.0.x+ | Planned |

### 24.2 Migration Tool

```bash
# Check config version
rootlift config version

# Validate current config
rootlift config validate

# Migrate to newer version
rootlift config migrate --from=1 --to=2

# Dry-run migration
rootlift config migrate --from=1 --to=2 --dry-run

# Backup and migrate
rootlift config migrate --from=1 --to=2 --backup
```

### 24.3 Breaking Changes Policy

```
┌─────────────────────────────────────────────────────────────────┐
│                  Breaking Changes Policy                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Minor Versions (1.1, 1.2, etc.):                               │
│  • No breaking changes to config format                         │
│  • New optional fields only                                     │
│  • Deprecation warnings for future removals                     │
│                                                                  │
│  Major Versions (2.0, 3.0, etc.):                               │
│  • May include breaking changes                                 │
│  • Migration tool provided                                      │
│  • Deprecation period: 6 months minimum                         │
│  • Documentation for all changes                                │
│                                                                  │
│  Deprecation Process:                                           │
│  1. v1.5: Feature X deprecated (warning logged)                 │
│  2. v1.6-1.9: Continue to work with warning                    │
│  3. v2.0: Feature X removed                                     │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 24.4 Config Changelog

```yaml
# Example: Changes from v1 to v2 (hypothetical)
version: "2"

# v2 changes:
#
# RENAMED:
#   defaults.bandwidth_limit → defaults.transfer.bandwidth_limit
#   hosts.*.credential → hosts.*.credentials (plural)
#
# REMOVED:
#   defaults.legacy_mode (use explicit backend instead)
#
# NEW:
#   defaults.transfer.compression: auto
#   defaults.transfer.resume: true
#   paths.dynamic.*.cache_ttl: 300
#
# STRUCTURAL:
#   credentials section now required (was optional in v1)
```

---

## 25. Future Extensions (Expanded)

### 25.1 Planned Features (v1.x)

| Feature | Priority | Description | ETA |
|---------|----------|-------------|-----|
| SFTP backend | Medium | Alternative to tar streaming | v1.2 |
| Compression options | Low | gzip/zstd for transfer | v1.3 |
| Include/exclude patterns | Medium | Filter files in directories | v1.2 |
| Watch mode | Low | Continuous sync on remote changes | v1.4 |
| Config includes | Medium | `!include other.yaml` support | v1.2 |

### 25.2 Potential Features (v2.x)

| Feature | Description | Complexity |
|---------|-------------|------------|
| Agent mode | Long-running daemon with REST API | High |
| Web UI | Browser-based job management | High |
| Encryption at rest | Encrypt downloaded files | Medium |
| S3/GCS upload | Direct upload to cloud storage | Medium |
| Metrics export | Prometheus/StatsD integration | Low |

### 25.3 SDK / Library Mode

| Feature | Description | Status |
|---------|-------------|--------|
| Async Python API | `await rl.fetch(...)` | v1.1 |
| Sync wrapper | `rl.fetch_sync(...)` | v1.1 |
| Event callbacks | Progress, completion, error hooks | v1.1 |
| Custom backends | Plugin interface | v1.2 |
| Type hints | Full mypy compatibility | v1.0 |

### 25.4 Plugin System

| Plugin Type | v1.x | v2.x |
|-------------|------|------|
| Backend plugins | ✅ | ✅ |
| Credential plugins | ✅ | ✅ |
| Path selector plugins | ❌ | ✅ |
| Post-processor plugins | ❌ | ✅ |
| Notifier plugins | ❌ | ✅ |

### 25.5 Integration Roadmap

| Integration | Status | Version | Notes |
|-------------|--------|---------|-------|
| GitHub Actions | ✅ Ready | v1.0 | Native support |
| GitLab CI | ✅ Ready | v1.0 | Native support |
| Jenkins | ✅ Ready | v1.0 | Native support |
| n8n | ✅ Ready | v1.0 | Execute Command node |
| Ansible | 📋 Planned | v1.1 | Custom module |
| Terraform | 📋 Planned | v2.0 | Provider for file state |
| Kubernetes | 📋 Planned | v2.0 | CronJob and Operator |
| Airflow | 📋 Planned | v1.2 | Custom operator |
| Prefect | 📋 Planned | v1.2 | Task integration |

---

## Appendix A: Glossary

| Term | Definition |
|------|------------|
| Backend | Transfer implementation (Paramiko or rsync) |
| Job | Single file/directory download task |
| Host key | Server's SSH public key for verification |
| NOPASSWD | sudoers directive allowing passwordless sudo |
| Streaming | Transferring data via stdout without temp files |
| Delta sync | Transferring only changed portions of files |

## Appendix B: References

- [Paramiko Documentation](https://docs.paramiko.org/)
- [rsync man page](https://linux.die.net/man/1/rsync)
- [SSH Key Best Practices (NIST)](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-57pt1r5.pdf)
- [sudoers manual](https://www.sudo.ws/docs/man/sudoers.man/)
- [OWASP Secure Coding Practices](https://owasp.org/www-project-secure-coding-practices-quick-reference-guide/)

---

*Document generated: 2026-01-17*
*RootLift Specification v2.0.0*
