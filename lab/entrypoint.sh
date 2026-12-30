#!/bin/sh
set -e

# Start LLDP daemon for L2 neighbor discovery
lldpd -c -k -M 4

# Start SSH daemon for Netmiko read-only discovery
/usr/sbin/sshd

# Hand off to FRR's standard startup
exec /usr/lib/frr/docker-start
