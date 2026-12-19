const MODE_LABELS = { check: "dry run", apply: "apply" };

function present(value) {
  return value !== null && value !== undefined && value !== "";
}

function joined(value) {
  return Array.isArray(value) ? value.join(", ") : String(value);
}

function hostPort(host, port) {
  return present(port) ? `${host}:${port}` : host;
}

export function ansibleModeLabel(mode) {
  return MODE_LABELS[mode] || mode || null;
}

function inventoryName(ansible) {
  return ansible.cluster || ansible.host_group || ansible.inventory || null;
}

export function ansibleTarget(ansible) {
  if (!ansible) return null;
  if (ansible.host) return hostPort(ansible.host, ansible.port);
  const parts = [inventoryName(ansible), ansible.limit].filter(present);
  return parts.length ? parts.join(" / ") : null;
}

export function ansibleDetails(ansible) {
  if (!ansible) return [];
  const inventory = inventoryName(ansible);
  const sshKey = ansible.ssh_key_fingerprint
    ? `${ansible.ssh_secret} (${ansible.ssh_key_fingerprint})`
    : ansible.ssh_secret;
  const rows = [
    { label: "Playbook", value: ansible.playbook, mono: true },
    { label: "Mode", value: ansibleModeLabel(ansible.mode) },
    {
      label: "Inventory",
      value: inventory && ansible.source ? `${ansible.source}: ${inventory}` : inventory,
    },
    { label: "Limit", value: ansible.limit, mono: true },
    { label: "Tags", value: present(ansible.tags) ? joined(ansible.tags) : null },
    { label: "Host", value: ansible.host && hostPort(ansible.host, ansible.port), mono: true },
    {
      label: "Reference host",
      value: ansible.reference_host && hostPort(ansible.reference_host, ansible.reference_port),
      mono: true,
    },
    { label: "Password from", value: ansible.password_source },
    { label: "Exit code", value: present(ansible.exit_code) ? String(ansible.exit_code) : null },
    { label: "Run dir", value: ansible.run_dir, mono: true },
    { label: "CI job", value: ansible.ci_job_url, href: ansible.ci_job_url, title: "Open the CI job" },
    { label: "CI user", value: ansible.ci_user },
    { label: "SSH key", value: present(ansible.ssh_secret) ? sshKey : null, mono: true },
  ];
  return rows.filter((row) => present(row.value));
}
