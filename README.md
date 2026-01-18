# RootLift

**Cross-platform CLI tool for securely downloading root-owned files from remote Linux servers via SSH.**

RootLift solves a common DevOps challenge: downloading files that require root/sudo access from remote servers. Whether
you're collecting logs, backing up configurations, or retrieving protected files, RootLift handles the complexity of
sudo elevation, cross-platform compatibility, and reliable transfers.

## Features

- **Cross-Platform**: Works on Windows, Linux, and macOS
- **Dual Backend**: Automatic selection between Paramiko (Windows) and rsync (Linux/macOS)
- **Smart Sudo**: Configurable sudo modes (`false`/`true`/`auto`) per path or job
- **Batch Operations**: Download from multiple hosts in parallel, run all jobs at once
- **Checksum Verification**: MD5, SHA256, SHA512 integrity checks
- **Retry Logic**: Exponential backoff with jitter for transient failures
- **Flexible Configuration**: YAML config with environment variable expansion
- **Multiple Credential Sources**: Files, environment variables, CLI arguments
- **Progress Reporting**: Real-time transfer progress with Rich
- **Webhook Notifications**: Integrate with Slack, Discord, or custom endpoints

## Quick Start

### Installation

```bash
# From PyPI (when published)
pip install rootlift

# From source
git clone https://github.com/lHumaNl/RootLift.git
cd RootLift
pip install -e .
```

### Basic Usage

```bash
# Download a single file
rootlift fetch -H server.example.com -r /var/log/syslog -L ./logs/

# Download a directory
rootlift fetch -H server.example.com -r /etc/nginx/ -L ./backup/

# With custom SSH settings
rootlift fetch -H server.example.com -r /var/log/auth.log \
    -u admin -k ~/.ssh/mykey -P 2222 -L ./logs/

# Verify with checksum
rootlift fetch -H server.example.com -r /etc/passwd \
    --checksum sha256 -L ./backup/
```

### Using Configuration Files

```bash
# Generate a sample configuration
rootlift init -o rootlift.yaml

# List available jobs
rootlift run

# Run a configured job
rootlift run -j fetch-logs

# Run multiple jobs
rootlift run -j fetch-logs -j backup-configs

# Run ALL configured jobs
rootlift run --all

# Run with a specific profile
rootlift run -j fetch-logs -p production

# List configured items
rootlift list --hosts --jobs
```

## Requirements

### Local Machine

- Python 3.9+
- For rsync backend (Linux/macOS): rsync installed

### Remote Server

- SSH access with key-based authentication
- For root-owned files: passwordless sudo configured (or use `sudo: auto`)
- For rsync backend: rsync installed on remote

### Sudo Configuration

RootLift can work with or without sudo, depending on file permissions.

#### Sudo Modes

The `sudo` option controls how RootLift uses sudo for remote commands:

| Value   | Description                                        |
|---------|----------------------------------------------------|
| `false` | Never use sudo (only access user-owned files)      |
| `true`  | Always use sudo (requires passwordless sudo)       |
| `auto`  | Try without sudo first, fallback to sudo if needed |

**Default**: `auto` - This is the safest option that works for both user-owned and root-owned files.

#### Sudo Password (No NOPASSWD)

If you cannot configure passwordless sudo on the remote server, RootLift can prompt for or accept a sudo password:

**CLI Option:**

```bash
# Interactive prompt
rootlift fetch -H server -r /var/log/syslog -L ./logs/ --sudo-password
# Enter sudo password: ****

rootlift run -j daily-logs --sudo-password
```

**Environment Variable:**

```bash
export ROOTLIFT_SUDO_PASSWORD="your_password"
rootlift fetch -H server -r /var/log/syslog -L ./logs/

# Or per-credential
export ROOTLIFT_CRED_PRODUCTION_SUDO_PASSWORD="your_password"
```

**Configuration File:**

```yaml
credentials:
  production:
    user: admin
    ssh_key: ~/.ssh/id_rsa
    sudo_password: ${env:SUDO_PASSWORD}  # From environment (recommended)
```

> **Security Note**: Storing passwords in configuration files is less secure. Prefer using environment variables or the
> interactive `--sudo-password` prompt.

#### Configuration

```yaml
# Global default
defaults:
  sudo: auto

# Per-path override
paths:
  user-logs:
    type: file
    remote: /home/user/app.log
    sudo: false              # No sudo needed for user files

  system-logs:
    type: file
    remote: /var/log/syslog
    sudo: true               # Always use sudo for system files

# Per-job override
jobs:
  fetch-logs:
    host: server
    path: system-logs
    sudo: true               # Override for this job
```

#### Passwordless Sudo Setup

If you need to access root-owned files (`sudo: true` or `sudo: auto`), configure passwordless sudo on remote servers.
Add this to `/etc/sudoers` (use `visudo`):

```sudoers
# Allow specific user to run commands without password
username ALL=(ALL) NOPASSWD: /bin/cat, /bin/tar, /usr/bin/rsync, /usr/bin/find, /usr/bin/stat, /usr/bin/test, /usr/bin/md5sum, /usr/bin/sha256sum, /usr/bin/sha512sum

# Or allow all commands (less secure)
username ALL=(ALL) NOPASSWD: ALL
```

## Configuration

RootLift uses YAML configuration files. It searches for configuration in this order:

1. Path specified with `-c/--config`
2. `ROOTLIFT_CONFIG` environment variable
3. `./rootlift.yaml` or `./rootlift.yml`
4. `~/.config/rootlift/config.yaml`
5. `~/.rootlift.yaml`
6. `/etc/rootlift/config.yaml` (Linux/macOS only)

### Configuration Structure

```yaml
# Version (optional)
version: "1"

# Default settings
defaults:
  user: ${env:USER}
  port: 22
  key: ~/.ssh/id_rsa
  retries: 3
  transfer_timeout: 300
  checksum: none
  backend: auto
  host_key_check: warn
  sudo: auto             # Sudo mode: false|true|auto

# Host definitions
hosts:
  web-server:
    address: 192.168.1.10

  db-server:
    address: db.example.com
    user: dbadmin
    port: 2222

# Host groups for batch operations
host_groups:
  production:
    hosts:
      - name: prod-1
        address: 10.0.1.10
      - name: prod-2
        address: 10.0.1.11

# Path definitions
paths:
  nginx-logs:
    type: directory
    remote: /var/log/nginx
    exclude:
      - "*.gz"
      - "*.old"

  latest-backup:
    type: file
    base_path: /var/backups
    selector: newest
    pattern: "backup-*.tar.gz"

# Job definitions
jobs:
  fetch-logs:
    host: web-server
    path: nginx-logs
    local_path: ./logs/{host}/{date}/
    parallel_hosts: 3

# Credentials (optional, can be in separate file)
credentials:
  default:
    user: admin
    ssh_key: ~/.ssh/id_rsa

# Environment-specific profiles
profiles:
  production:
    defaults:
      host_key_check: strict
      checksum: sha256
```

### Environment Variable Expansion

Configuration values support environment variable expansion:

```yaml
defaults:
  user: ${env:SSH_USER}           # Required variable
  user: ${env:SSH_USER|admin}     # With default value
  key: ${env:SSH_KEY_PATH}

credentials:
  production:
    ssh_key_passphrase: ${env:SSH_PASSPHRASE}
```

### Template Variables in Paths

Local paths support template variables:

| Variable     | Description      | Example               |
|--------------|------------------|-----------------------|
| `{host}`     | Host name        | `prod-web-1`          |
| `{address}`  | Host IP/hostname | `192.168.1.10`        |
| `{date}`     | Current date     | `2024-01-15`          |
| `{datetime}` | Date and time    | `2024-01-15_14-30-00` |
| `{time}`     | Current time     | `14-30-00`            |
| `{user}`     | SSH username     | `admin`               |
| `{job}`      | Job name         | `fetch-logs`          |
| `{path}`     | Path name        | `nginx-logs`          |
| `{year}`     | Year             | `2024`                |
| `{month}`    | Month            | `01`                  |
| `{day}`      | Day              | `15`                  |

Example:

```yaml
local_path: ./backups/{host}/{year}/{month}/{day}/{path}/
# Result: ./backups/prod-web-1/2024/01/15/nginx-logs/
```

## Configuration Reference

### `defaults` Section

| Key                | Type    | Description                                           | Default             | Required |
|--------------------|---------|-------------------------------------------------------|---------------------|----------|
| `user`             | string  | SSH username                                          | Current system user | No       |
| `port`             | integer | SSH port                                              | `22`                | No       |
| `key`              | string  | Path to SSH private key                               | `~/.ssh/id_rsa`     | No       |
| `connect_timeout`  | integer | Connection timeout (seconds)                          | `30`                | No       |
| `command_timeout`  | integer | Command execution timeout (seconds)                   | `60`                | No       |
| `transfer_timeout` | integer | Transfer timeout (seconds)                            | `300`               | No       |
| `retries`          | integer | Number of retry attempts                              | `3`                 | No       |
| `retry_delay`      | integer | Initial delay between retries (seconds)               | `5`                 | No       |
| `retry_backoff`    | string  | Backoff strategy: `none`, `linear`, `exponential`     | `exponential`       | No       |
| `retry_max_delay`  | integer | Maximum delay between retries (seconds)               | `300`               | No       |
| `bandwidth_limit`  | integer | Bandwidth limit in KB/s (0 = unlimited)               | `0`                 | No       |
| `checksum`         | string  | Checksum algorithm: `none`, `md5`, `sha256`, `sha512` | `none`              | No       |
| `preserve`         | boolean | Preserve file attributes                              | `true`              | No       |
| `host_key_check`   | string  | Host key verification: `strict`, `warn`, `disable`    | `strict`            | No       |
| `sudo`             | string  | Sudo mode: `false`, `true`, `auto`                    | `auto`              | No       |
| `backend`          | string  | Transfer backend: `auto`, `paramiko`, `rsync`         | `auto`              | No       |
| `log_level`        | string  | Logging level: `debug`, `info`, `warn`, `error`       | `info`              | No       |
| `log_format`       | string  | Log format: `text`, `json`                            | `text`              | No       |

### `hosts` Section

| Key                   | Type    | Description                         | Default       | Required |
|-----------------------|---------|-------------------------------------|---------------|----------|
| `address`             | string  | Hostname or IP address              | -             | **Yes**  |
| `user`                | string  | SSH username for this host          | From defaults | No       |
| `port`                | integer | SSH port for this host              | From defaults | No       |
| `key`                 | string  | SSH key path for this host          | From defaults | No       |
| `connect_timeout`     | integer | Connection timeout for this host    | From defaults | No       |
| `credential`          | string  | Reference to named credential       | -             | No       |
| `credential_override` | object  | Override specific credential fields | -             | No       |

### `paths` Section (Static)

| Key           | Type   | Description                                 | Default         | Required |
|---------------|--------|---------------------------------------------|-----------------|----------|
| `type`        | string | Path type: `file`, `directory`, `bundle`    | `file`          | No       |
| `remote`      | string | Remote path                                 | -               | **Yes**  |
| `files`       | list   | List of files (for `bundle` type)           | `[]`            | No       |
| `local_name`  | string | Override local filename                     | Remote filename | No       |
| `description` | string | Human-readable description                  | -               | No       |
| `exclude`     | list   | Glob patterns to exclude                    | `[]`            | No       |
| `sudo`        | string | Sudo mode override: `false`, `true`, `auto` | From defaults   | No       |

### `paths` Section (Dynamic)

| Key           | Type    | Description                                 | Default       | Required |
|---------------|---------|---------------------------------------------|---------------|----------|
| `type`        | string  | Path type: `file`, `directory`              | `file`        | No       |
| `base_path`   | string  | Base directory for file selection           | -             | **Yes**  |
| `selector`    | string  | Selection strategy (see below)              | -             | **Yes**  |
| `pattern`     | string  | Glob pattern for file matching              | `*`           | No       |
| `description` | string  | Human-readable description                  | -             | No       |
| `sort_by`     | string  | Sort field: `mtime`, `name`, `size`         | `mtime`       | No       |
| `sort_order`  | string  | Sort order: `asc`, `desc`                   | `desc`        | No       |
| `index`       | integer | Index for `nth` selector                    | `0`           | No       |
| `limit`       | integer | Max files for `all_matching`                | -             | No       |
| `days`        | integer | Days ago for `days_ago` selector            | `0`           | No       |
| `sudo`        | string  | Sudo mode override: `false`, `true`, `auto` | From defaults | No       |

**Selector types**: `latest`, `oldest`, `newest_by_name`, `oldest_by_name`, `largest`, `smallest`, `nth`,
`all_matching`, `today`, `yesterday`, `days_ago`

### `jobs` Section

| Key                   | Type    | Description                                 | Default       | Required |
|-----------------------|---------|---------------------------------------------|---------------|----------|
| `description`         | string  | Human-readable description                  | -             | No       |
| `host`                | string  | Single host reference                       | -             | No*      |
| `hosts`               | list    | List of host references                     | `[]`          | No*      |
| `host_group`          | string  | Host group reference                        | -             | No*      |
| `host_groups`         | list    | List of host group references               | `[]`          | No*      |
| `path`                | string  | Single path reference                       | -             | No**     |
| `paths`               | list    | List of path references                     | `[]`          | No**     |
| `inline_path`         | object  | Inline path definition                      | -             | No**     |
| `local_path`          | string  | Local destination (supports templates)      | `./`          | No       |
| `timeout`             | integer | Transfer timeout override                   | From defaults | No       |
| `retries`             | integer | Retry count override                        | From defaults | No       |
| `bandwidth_limit`     | integer | Bandwidth limit override                    | From defaults | No       |
| `checksum`            | string  | Checksum algorithm override                 | From defaults | No       |
| `sudo`                | string  | Sudo mode override: `false`, `true`, `auto` | From defaults | No       |
| `parallel_hosts`      | integer | Number of parallel host transfers           | `1`           | No       |
| `credential_override` | object  | Override credential fields                  | -             | No       |
| `on_success`          | list    | Actions to run on success                   | `[]`          | No       |
| `on_error`            | list    | Actions to run on error                     | `[]`          | No       |

\* At least one host specification required: `host`, `hosts`, `host_group`, or `host_groups`

\** At least one path specification required: `path`, `paths`, or `inline_path`

### `credentials` Section

| Key                  | Type    | Description                | Default | Required |
|----------------------|---------|----------------------------|---------|----------|
| `user`               | string  | SSH username               | -       | No       |
| `ssh_key`            | string  | Path to SSH private key    | -       | No       |
| `ssh_key_content`    | string  | SSH private key content    | -       | No       |
| `ssh_key_passphrase` | string  | SSH key passphrase         | -       | No       |
| `sudo_password`      | string  | Password for sudo commands | -       | No       |
| `port`               | integer | SSH port                   | `22`    | No       |

### `host_groups` Section

| Key                   | Type   | Description                  | Default | Required |
|-----------------------|--------|------------------------------|---------|----------|
| `credential`          | string | Default credential for group | -       | No       |
| `credential_override` | object | Override credential fields   | -       | No       |
| `hosts`               | list   | List of host definitions     | -       | **Yes**  |

Each host in `hosts` list:

| Key       | Type    | Description            | Default             | Required |
|-----------|---------|------------------------|---------------------|----------|
| `name`    | string  | Host display name      | From address        | No       |
| `address` | string  | Hostname or IP address | -                   | **Yes**  |
| `user`    | string  | SSH username override  | From group/defaults | No       |
| `port`    | integer | SSH port override      | From group/defaults | No       |
| `key`     | string  | SSH key path override  | From group/defaults | No       |

### Environment Variables

| Variable                             | Description                            | Example                     |
|--------------------------------------|----------------------------------------|-----------------------------|
| `ROOTLIFT_CONFIG`                    | Path to configuration file             | `/etc/rootlift/config.yaml` |
| `ROOTLIFT_SUDO_PASSWORD`             | Global sudo password                   | `mysecret`                  |
| `ROOTLIFT_CRED_{NAME}_USER`          | SSH user for credential NAME           | `admin`                     |
| `ROOTLIFT_CRED_{NAME}_KEY`           | SSH key path for credential NAME       | `~/.ssh/prod_key`           |
| `ROOTLIFT_CRED_{NAME}_KEY_CONTENT`   | SSH key content for credential NAME    | `-----BEGIN...`             |
| `ROOTLIFT_CRED_{NAME}_PASSPHRASE`    | SSH key passphrase for credential NAME | `keypass`                   |
| `ROOTLIFT_CRED_{NAME}_PORT`          | SSH port for credential NAME           | `2222`                      |
| `ROOTLIFT_CRED_{NAME}_SUDO_PASSWORD` | Sudo password for credential NAME      | `sudopass`                  |

Replace `{NAME}` with the uppercase credential name (hyphens become underscores).

**Example:**

```bash
# For credential "production"
export ROOTLIFT_CRED_PRODUCTION_USER=deploy
export ROOTLIFT_CRED_PRODUCTION_KEY=~/.ssh/deploy_key
export ROOTLIFT_CRED_PRODUCTION_SUDO_PASSWORD=secret
```

## CLI Reference

### Global Options

| Option        | Short | Description                                     | Default     | Required |
|---------------|-------|-------------------------------------------------|-------------|----------|
| `--config`    | `-c`  | Path to configuration file                      | Auto-detect | No       |
| `--profile`   | `-p`  | Configuration profile to use                    | -           | No       |
| `--log-level` | `-l`  | Logging level: `debug`, `info`, `warn`, `error` | `info`      | No       |
| `--quiet`     | `-q`  | Suppress non-error output                       | `false`     | No       |
| `--no-color`  | -     | Disable colored output                          | `false`     | No       |
| `--json`      | -     | Output in JSON format                           | `false`     | No       |
| `--version`   | -     | Show version and exit                           | -           | No       |
| `--help`      | -     | Show help message                               | -           | No       |

### Commands

#### `fetch` - Download files/directories

| Option              | Short | Description                                           | Default                | Required |
|---------------------|-------|-------------------------------------------------------|------------------------|----------|
| `--host`            | `-H`  | Remote host (name or address)                         | -                      | **Yes**  |
| `--remote`          | `-r`  | Remote file or directory path                         | -                      | **Yes**  |
| `--local`           | `-L`  | Local destination path                                | Current dir + filename | No       |
| `--user`            | `-u`  | SSH username                                          | Current user           | No       |
| `--key`             | `-k`  | SSH private key path                                  | `~/.ssh/id_rsa`        | No       |
| `--port`            | `-P`  | SSH port                                              | `22`                   | No       |
| `--backend`         | `-b`  | Transfer backend: `auto`, `paramiko`, `rsync`         | `auto`                 | No       |
| `--checksum`        | -     | Checksum algorithm: `none`, `md5`, `sha256`, `sha512` | `none`                 | No       |
| `--timeout`         | `-t`  | Transfer timeout in seconds                           | `300`                  | No       |
| `--retries`         | -     | Number of retry attempts                              | `3`                    | No       |
| `--bandwidth-limit` | -     | Bandwidth limit in KB/s (0 = unlimited)               | `0`                    | No       |
| `--dry-run`         | `-n`  | Show what would be transferred                        | `false`                | No       |
| `--sudo-password`   | -     | Prompt for sudo password interactively                | `false`                | No       |

**Examples:**

```bash
# Basic file download
rootlift fetch -H server -r /var/log/syslog -L ./logs/

# Download with verification
rootlift fetch -H server -r /etc/nginx/ --checksum sha256 -L ./backup/

# Limit bandwidth to 1 MB/s
rootlift fetch -H server -r /var/log/ --bandwidth-limit 1024 -L ./logs/

# Dry run (show what would happen)
rootlift fetch -H server -r /var/log/syslog -L ./logs/ --dry-run
```

#### `run` - Execute configured jobs

| Option                | Short | Description                                 | Default | Required |
|-----------------------|-------|---------------------------------------------|---------|----------|
| `--job`               | `-j`  | Job name (can specify multiple times)       | -       | No*      |
| `--all`               | `-a`  | Run all configured jobs                     | `false` | No*      |
| `--parallel`          | `-P`  | Number of parallel transfers per job        | `1`     | No       |
| `--dry-run`           | `-n`  | Show what would be transferred              | `false` | No       |
| `--continue-on-error` | -     | Continue with other hosts/jobs if one fails | `false` | No       |
| `--sudo-password`     | -     | Prompt for sudo password interactively      | `false` | No       |

\* At least one of `--job` or `--all` is required. If neither specified, shows available jobs.

**Examples:**

```bash
# List available jobs (no arguments)
rootlift run

# Run a single job
rootlift run -j daily-logs

# Run multiple specific jobs
rootlift run -j fetch-logs -j backup-configs

# Run ALL configured jobs
rootlift run --all
rootlift run -a

# Run all jobs with parallelism
rootlift run --all --parallel 5

# Run with specific profile
rootlift run -j backup-all -p production

# Dry run
rootlift run --all --dry-run

# Continue even if some jobs fail
rootlift run --all --continue-on-error
```

#### `test` - Test connectivity

| Option        | Short | Description                    | Default         | Required |
|---------------|-------|--------------------------------|-----------------|----------|
| `--host`      | `-H`  | Remote host to test            | -               | **Yes**  |
| `--user`      | `-u`  | SSH username                   | Current user    | No       |
| `--key`       | `-k`  | SSH private key path           | `~/.ssh/id_rsa` | No       |
| `--port`      | `-P`  | SSH port                       | `22`            | No       |
| `--test-sudo` | -     | Test sudo access               | `false`         | No       |
| `--test-path` | -     | Test access to a specific path | -               | No       |

**Examples:**

```bash
# Test basic connectivity
rootlift test -H server -u admin

# Test sudo access
rootlift test -H server --test-sudo

# Test access to specific path
rootlift test -H server --test-path /var/log/secure
```

#### `list` - List configuration items

| Option    | Short | Description           | Default | Required |
|-----------|-------|-----------------------|---------|----------|
| `--hosts` | -     | List configured hosts | `false` | No       |
| `--jobs`  | -     | List configured jobs  | `false` | No       |
| `--paths` | -     | List configured paths | `false` | No       |

If no options specified, lists all items.

**Examples:**

```bash
# List all
rootlift list

# List only hosts
rootlift list --hosts

# List as JSON
rootlift list --jobs --json
```

#### `init` - Generate sample configuration

| Option     | Short | Description                           | Default | Required |
|------------|-------|---------------------------------------|---------|----------|
| `--output` | `-o`  | Output file path                      | stdout  | No       |
| `--full`   | -     | Generate full config with all options | `false` | No       |

**Examples:**

```bash
# Print sample config to stdout
rootlift init

# Save to file
rootlift init -o rootlift.yaml

# Generate full configuration
rootlift init -o rootlift.yaml --full
```

## Backends

RootLift uses two backends for file transfers:

### Paramiko Backend (Default on Windows)

- Pure Python implementation using Paramiko SSH library
- Uses `sudo cat` for files and `sudo tar` for directories
- Works on all platforms without external dependencies
- Best for: Windows users, environments without rsync

### Rsync Backend (Default on Linux/macOS)

- Uses native rsync with `--rsync-path="sudo rsync"`
- Faster for large directories with incremental sync
- Requires rsync on both local and remote machines
- Best for: Large transfers, incremental backups

### Backend Selection

```yaml
defaults:
  backend: auto      # Auto-select based on OS (default)
  backend: paramiko  # Force Paramiko
  backend: rsync     # Force rsync
```

Or via CLI:

```bash
rootlift fetch -H server -r /path --backend paramiko
```

## Credentials Management

### Priority Order

Credentials are resolved in this order (highest priority first):

1. CLI arguments (`--user`, `--key`)
2. Environment variables (`ROOTLIFT_CRED_*`)
3. Host-specific settings in config
4. Named credential reference
5. Default settings

### Credential Sources

#### Configuration File

```yaml
credentials:
  production:
    user: deploy
    ssh_key: ~/.ssh/deploy_key
    ssh_key_passphrase: ${env:KEY_PASSPHRASE}
```

#### Environment Variables

```bash
# Pattern: ROOTLIFT_CRED_{NAME}_{FIELD}
export ROOTLIFT_CRED_PRODUCTION_USER=deploy
export ROOTLIFT_CRED_PRODUCTION_KEY=~/.ssh/deploy_key
export ROOTLIFT_CRED_PRODUCTION_PASSPHRASE=secret
```

#### Separate Credentials File

For better security, store credentials separately:

```yaml
# ~/.config/rootlift/credentials.yaml
credentials:
  production:
    user: deploy
    ssh_key: ~/.ssh/deploy_key
```

Set restrictive permissions:

```bash
chmod 600 ~/.config/rootlift/credentials.yaml
```

### Placeholder Syntax

Credentials support placeholder syntax:

```yaml
credentials:
  secure:
    user: ${env:SSH_USER}              # Environment variable
    user: ${env:SSH_USER|default}      # With default
    ssh_key: ${file:~/.ssh/keypath}    # Read from file
    passphrase: ${cli:passphrase}      # From CLI --arg:passphrase=value
```

## Error Handling

### Exit Codes

| Code | Description              |
|------|--------------------------|
| 0    | Success                  |
| 1    | General error            |
| 2    | Connection failed        |
| 3    | Authentication failed    |
| 4    | Permission denied (sudo) |
| 5    | Remote file not found    |
| 6    | Checksum mismatch        |
| 7    | Timeout exceeded         |
| 8    | Partial failure (batch)  |
| 10   | Lock conflict            |
| 130  | Interrupted (Ctrl+C)     |

### Retry Behavior

RootLift automatically retries transient failures:

- Connection timeouts
- Network errors
- Transfer interruptions

Configure retry behavior:

```yaml
defaults:
  retries: 3              # Max retry attempts

# Or per-job
jobs:
  critical-backup:
    retries: 5
    timeout: 600
```

Retry uses exponential backoff with jitter:

- Initial delay: 5 seconds
- Backoff multiplier: 2x
- Max delay: 60 seconds
- Jitter: ±20%

## Logging

### Log Levels

```bash
rootlift fetch -H server -r /path --log-level debug
```

| Level | Description                   |
|-------|-------------------------------|
| debug | Verbose debugging information |
| info  | Normal operational messages   |
| warn  | Warning messages              |
| error | Error messages only           |

### JSON Output

For parsing in scripts or CI/CD:

```bash
rootlift fetch -H server -r /path --json
```

Output:

```json
{
  "success": true,
  "host": "server",
  "remote_path": "/var/log/syslog",
  "local_path": "./logs/syslog",
  "bytes_transferred": 1048576,
  "duration_seconds": 2.5,
  "checksum": "a1b2c3d4..."
}
```

### Log Files

```yaml
defaults:
  log_file: ./rootlift.log
```

## Notifications

### Webhook Configuration

```yaml
notifications:
  webhook:
    url: https://hooks.slack.com/services/xxx
    events:
      - job_started
      - job_complete
      - job_failed
    headers:
      Authorization: Bearer ${env:WEBHOOK_TOKEN}
    timeout: 30
    retry_count: 3
```

### Webhook Payload

```json
{
  "event": "job_complete",
  "timestamp": "2024-01-15T14:30:00Z",
  "job_name": "daily-logs",
  "success": true,
  "duration_seconds": 45.2,
  "bytes_transferred": 10485760,
  "details": {
    "hosts_successful": 3,
    "hosts_failed": 0
  }
}
```

## CI/CD Integration

### GitHub Actions

```yaml
name: Collect Logs
on:
  schedule:
    - cron: '0 */6 * * *'

jobs:
  collect:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install RootLift
        run: pip install rootlift

      - name: Setup SSH Key
        run: |
          mkdir -p ~/.ssh
          echo "${{ secrets.SSH_PRIVATE_KEY }}" > ~/.ssh/id_rsa
          chmod 600 ~/.ssh/id_rsa

      - name: Collect Logs
        run: rootlift run -j collect-logs --json
        env:
          ROOTLIFT_CRED_DEFAULT_USER: ${{ secrets.SSH_USER }}
```

### GitLab CI

```yaml
collect-logs:
  image: python:3.11
  script:
    - pip install rootlift
    - mkdir -p ~/.ssh
    - echo "$SSH_PRIVATE_KEY" > ~/.ssh/id_rsa
    - chmod 600 ~/.ssh/id_rsa
    - rootlift run -j daily-logs
  only:
    - schedules
```

### Jenkins Pipeline

```groovy
pipeline {
    agent any
    stages {
        stage('Collect Logs') {
            steps {
                withCredentials([sshUserPrivateKey(credentialsId: 'server-key', keyFileVariable: 'SSH_KEY')]) {
                    sh '''
                        pip install rootlift
                        rootlift fetch -H ${SERVER} -r /var/log/app.log \
                            -k ${SSH_KEY} -L ./logs/
                    '''
                }
            }
        }
    }
}
```

## SDK / Library Usage

RootLift can be used as a Python library:

```python
from rootlift.transfer.engine import TransferEngine, TransferJob
from rootlift.credentials.resolver import Credential, CredentialResolver
from rootlift.config.models import Config, BackendType, ChecksumType, SudoMode

# Create credential
credential = Credential(
    user="admin",
    ssh_key_path="~/.ssh/id_rsa",
    port=22,
)

# Create transfer job
job = TransferJob(
    host="server.example.com",
    address="192.168.1.10",
    remote_path="/var/log/syslog",
    local_path="./logs/syslog",
    credential=credential,
    checksum=ChecksumType.SHA256,
    timeout=300,
    retries=3,
    sudo=SudoMode.AUTO,  # false, true, or auto
)

# Execute transfer
config = Config()
resolver = CredentialResolver()
engine = TransferEngine(config, resolver)

result = engine.execute_jobs([job])
for r in result:
    if r.success:
        print(f"Downloaded {r.transfer_result.bytes_transferred} bytes")
    else:
        print(f"Failed: {r.error}")
```

## Troubleshooting

### Connection Issues

**Problem**: Connection refused

```
ConnectionRefusedError: Connection refused by remote host
```

**Solutions**:

- Verify SSH service is running: `systemctl status sshd`
- Check firewall rules: `sudo iptables -L`
- Verify correct port: `ssh -p PORT user@host`

---

**Problem**: Authentication failed

```
AuthenticationError: SSH authentication failed
```

**Solutions**:

- Verify key permissions: `chmod 600 ~/.ssh/id_rsa`
- Test SSH manually: `ssh -i ~/.ssh/key user@host`
- Check authorized_keys on remote server

---

**Problem**: Host key verification failed

```
HostKeyMismatchError: Host key verification failed
```

**Solutions**:

- If legitimate change: `ssh-keygen -R hostname`
- Investigate potential MITM attack
- Use `--host-key-check warn` temporarily

### Permission Issues

**Problem**: Sudo password required

```
SudoPasswordRequiredError: NOPASSWD not configured
```

**Solution**: Configure passwordless sudo (see Requirements section)

---

**Problem**: Permission denied on remote file

```
FilePermissionDeniedError: Cannot read remote file
```

**Solutions**:

- Verify sudo allows the command
- Check file exists: `sudo ls -la /path/to/file`
- Verify SELinux/AppArmor isn't blocking

### Transfer Issues

**Problem**: Transfer timeout

```
TransferTimeoutError: Transfer timed out after 300s
```

**Solutions**:

- Increase timeout: `--timeout 600`
- Check network connectivity
- Try limiting bandwidth: `--bandwidth-limit 1024`

---

**Problem**: Checksum mismatch

```
ChecksumMismatchError: Checksum verification failed
```

**Solutions**:

- File may have changed during transfer - retry
- Network corruption - retry with lower bandwidth
- Disable checksum temporarily: `--checksum none`

## Contributing

Contributions are welcome! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

```bash
# Setup development environment
git clone https://github.com/lHumaNl/rootlift.git
cd rootlift
pip install -e ".[dev]"

# Run tests
pytest

# Run linting
ruff check src/

# Run type checking
mypy src/
```

## License

MIT License - see [LICENSE](LICENSE) for details.

## Acknowledgments

- [Paramiko](https://www.paramiko.org/) - SSH library for Python
- [Click](https://click.palletsprojects.com/) - CLI framework
- [Rich](https://rich.readthedocs.io/) - Terminal formatting
- [PyYAML](https://pyyaml.org/) - YAML parser
