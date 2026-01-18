"""Init command implementation."""

BASIC_CONFIG = """# RootLift Configuration
# See documentation for full options

# Default settings
defaults:
  user: ${env:USER}
  port: 22
  retries: 3
  transfer_timeout: 300

# Host definitions
hosts:
  example-server:
    address: 192.168.1.100
    # credential: default

# Path definitions
paths:
  system-logs:
    type: directory
    remote: /var/log
    exclude:
      - "*.gz"
      - "*.old"

  nginx-config:
    type: directory
    remote: /etc/nginx

# Job definitions
jobs:
  fetch-logs:
    host: example-server
    path: system-logs
    local_path: ./downloads/{host}/{date}/
    retries: 3
"""

FULL_CONFIG = """# RootLift Configuration
# Full configuration with all available options

# Default settings applied to all transfers
defaults:
  # SSH username (can use environment variable)
  user: ${env:USER}

  # SSH port
  port: 22

  # Default SSH key path
  # key: ~/.ssh/id_rsa

  # Number of retry attempts
  retries: 3

  # Transfer timeout in seconds
  transfer_timeout: 300

  # Connection timeout in seconds
  connection_timeout: 30

  # Bandwidth limit in KB/s (0 = unlimited)
  bandwidth_limit: 0

  # Checksum algorithm: none, md5, sha256, sha512
  checksum: none

  # Backend selection: auto, paramiko, rsync
  backend: auto

  # Host key verification: strict, warn, disable
  host_key_check: warn

  # Logging level: debug, info, warn, error
  log_level: info

# Host definitions
hosts:
  # Simple host definition
  web-server:
    address: web.example.com

  # Host with custom settings
  db-server:
    address: db.example.com
    credential: db-credentials
    # Override default port
    # port: 2222

  # Host with inline credentials
  backup-server:
    address: 192.168.1.50
    user: backup
    key: ~/.ssh/backup_key

# Host groups for batch operations
host_groups:
  production:
    hosts:
      - name: prod-web-1
        address: 10.0.1.10
      - name: prod-web-2
        address: 10.0.1.11
      - name: prod-web-3
        address: 10.0.1.12

  staging:
    hosts:
      - name: stage-web
        address: 10.0.2.10

# Path definitions
paths:
  # Static file path
  nginx-access-log:
    type: file
    remote: /var/log/nginx/access.log

  # Static directory path
  nginx-config:
    type: directory
    remote: /etc/nginx
    exclude:
      - "*.bak"
      - ".git"

  # Directory with exclusions
  app-logs:
    type: directory
    remote: /var/log/myapp
    exclude:
      - "*.gz"
      - "*.old"
      - "debug.*"

  # Dynamic path - latest file
  latest-backup:
    type: file
    base_path: /backups
    selector: newest
    pattern: "backup-*.tar.gz"

  # Dynamic path - newest directory
  latest-deploy:
    type: directory
    base_path: /var/www/releases
    selector: newest

# Job definitions
jobs:
  # Simple single-host job
  fetch-nginx-logs:
    host: web-server
    path: nginx-access-log
    local_path: ./logs/{host}/nginx/
    checksum: sha256

  # Job targeting a host group
  collect-configs:
    host_group: production
    path: nginx-config
    local_path: ./configs/{host}/nginx/
    parallel_hosts: 3

  # Job with multiple paths
  full-backup:
    host: backup-server
    paths:
      - nginx-config
      - app-logs
    local_path: ./backup/{host}/{date}/{path}/
    retries: 5
    timeout: 600

  # Job with inline path
  quick-fetch:
    host: web-server
    inline_path:
      type: file
      remote: /tmp/report.txt
    local_path: ./reports/

# Credentials (prefer separate credentials file)
# credentials:
#   default:
#     user: admin
#     ssh_key: ~/.ssh/admin_key
#
#   db-credentials:
#     user: dbadmin
#     ssh_key: ~/.ssh/db_key

# Profile overrides for different environments
profiles:
  development:
    defaults:
      log_level: debug
      host_key_check: disable
    hosts:
      web-server:
        address: localhost
        port: 2222

  production:
    defaults:
      log_level: warn
      host_key_check: strict
      checksum: sha256

# Notification settings
# notifications:
#   webhook:
#     url: https://hooks.example.com/rootlift
#     events:
#       - job_complete
#       - job_failed
#     headers:
#       Authorization: Bearer ${env:WEBHOOK_TOKEN}
"""


def generate_config(full: bool = False) -> str:
    """
    Generate sample configuration.

    Args:
        full: Generate full configuration with all options

    Returns:
        Configuration content as string
    """
    if full:
        return FULL_CONFIG
    return BASIC_CONFIG
