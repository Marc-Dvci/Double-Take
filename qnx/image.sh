#!/bin/bash
# Run after sourcing qnxsdp-env.sh. Supply a public SSH key.
set -eu
key=$(realpath "${1:?public key required}")
dir=$(mktemp -d "$HOME/doubletake.XXXXXXXX")
echo "Building in $dir"
cd "$dir"
mkdir -p local/snippets
printf '#define __STARTUP_OPTS__ %s\n' "${STARTUP_OPTS:-}" >local/snippets/definitions.custom
cat >local/snippets/system_files.custom <<'EOF'
[uid=0 gid=0 perms=755] bin/ham=usr/sbin/ham
[uid=0 gid=0 perms=755] bin/sshd-auth=usr/libexec/sshd-auth
lib/libham.so.2=usr/lib/libham.so.2
EOF
cat >local/snippets/post_start.custom <<'EOF'
if [ ! -x /usr/libexec/sshd-auth ]; then
  ln -sPf /system/bin/sshd-auth /usr/libexec/sshd-auth
  STARTU_P(sshd_t,__SSHD_ID__) /system/bin/sshd -f /system/etc/ssh/sshd_config
fi
START_P(ham_t) /system/bin/ham
waitfor /proc/ham 10
EOF
mkqnximage --noprompt --force --build --type=qemu --arch=x86_64 --graphics=no --hostname=doubletake --cpu=2 \
  --ram=2G --sys-size=64 --proc=procnto-smp-instr --ssh-ident="$key" --secpol=no
echo "$dir/output"
if [ -n "${COPY_TO:-}" ]; then
  cp output/{ifs.bin,disk-qemu.vmdk,disk-qemu} "$COPY_TO/"
fi
