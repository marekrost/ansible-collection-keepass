# Ansible collection `marekrost.keepass`

Ansible-native passthrough of secrets from a running KeePassXC instance.

Operates as a counterpart to
[keepassxc-proxy-client](https://github.com/marekrost/keepassxc-proxy-client):
together with KeePassXC, they provide authenticated, master-password-free
delivery of secrets from the operator's workstation keyring into playbook
runtime.

## What's in the box

| Plugin / role                          | Purpose                                              |
|----------------------------------------|------------------------------------------------------|
| `marekrost.keepass.path` (lookup)      | Read a secret by `group/.../title` (primary)         |
| `marekrost.keepass.url`  (lookup)      | Read a secret by URL (alternative)                   |
| `marekrost.keepass.check_keyring`      | Preflight: verify the right `.kdbx` is unlocked      |
| `marekrost.keepass.create_association` | One-time onboarding wrapper                          |

## Requirements (operator workstation)

- KeePassXC with **Browser Integration** enabled.
- [`uv`](https://docs.astral.sh/uv/) installed (provides `uvx`).
- A `.kdbx` open and unlocked.
- For path-based lookups: **Allow access to entries** enabled in the Browser
  Integration settings for this association.

The collection installs no Python dependencies; it invokes the pinned upstream
CLI on-demand via `uvx`.

## Onboarding (once per workstation)

```bash
uvx keepassxc-proxy-client create --save
# In KeePassXC: "Save key to database?" → type `ansible-devops` → Save
```

Or use the role:

```yaml
- hosts: localhost
  roles:
    - marekrost.keepass.create_association
```

## Usage

```yaml
- hosts: db_servers
  pre_tasks:
    - name: preflight — devops keyring
      ansible.builtin.import_role:
        name: marekrost.keepass.check_keyring

  tasks:
    - name: read mariadb root password
      ansible.builtin.set_fact:
        mariadb_root: "{{ lookup('marekrost.keepass.path', 'Root/Auto/cz-cra-01/mariadb-root') }}"

    - name: read a github token by URL
      ansible.builtin.set_fact:
        gh_token: "{{ lookup('marekrost.keepass.url', 'https://github.com', field='attr:token') }}"
```

## Conventions

- **Association id**: `ansible-devops` (or `ansible-<env>` per vault).
- **Vault layout**: secrets readable by automation live under a top-level
  `Auto/` group. KeePassXC's per-group "Allow access to entries" lets you scope
  exactly that subtree.
- **Sentinel entry**: `Root/_ansible-sentinel` with password
  `devops-keyring-ok`. The `check_keyring` preflight reads it and refuses to
  proceed if the value doesn't match — proof that the *right* `.kdbx` is open,
  not just any database that happens to share the association id.

### Per-vault sentinels

When you work across several `.kdbx` files, give each one its own sentinel:

```yaml
# group_vars/all.yml
keepass_sentinels:
  acme: "acme-keyring-ok"
  initech: "initech-keyring-ok"

# playbook
- ansible.builtin.import_role:
    name: marekrost.keepass.check_keyring
  vars:
    keepass_check_keyring_name: acme
    keepass_check_expected_value: "{{ keepass_sentinels.acme }}"
```

The path then becomes `Root/_ansible-sentinel-acme`.

### Sentinel rotation

1. Change the password of the sentinel entry inside KeePassXC.
2. Update `DEFAULT_SENTINEL_VALUE` in
   `plugins/module_utils/keepass_cli.py` (or the per-vault mapping in your
   playbook).
3. Commit both changes together.

## Exit-code mapping

The upstream CLI's exit codes translate to Ansible errors:

| CLI exit | Meaning surfaced to the operator                              |
|----------|---------------------------------------------------------------|
| 10       | KeePassXC not reachable                                       |
| 11       | Database locked                                               |
| 12       | Association not set up                                        |
| 13       | Entry not found                                               |
| 14       | Entry matched but the field is missing                        |
| 20       | KeePassXC protocol error                                      |

stderr from the CLI is passed through verbatim alongside the message.

## Non-CI by design

If KeePassXC isn't running and unlocked on the workstation, playbook execution
**fails loudly**. This collection is not intended for CI runners; use a
different secrets backend there.

## Versioning

The upstream CLI version is pinned in
`plugins/module_utils/keepass_cli.py` (`KEEPASSXC_PROXY_CLIENT_VERSION`).
Bumping it is a one-line change.

## Running the tests

```bash
uvx --with pytest pytest tests/unit -v
```

## License

MIT
