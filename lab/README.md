# FRR Containerlab Testbed

A lightweight 3-node FRR triangle (`r1` -- `r2` -- `r3` -- `r1`) running OSPF, LLDP (`lldpd`), and SSH (`readonly` / `sinapse-lab`).

## Build & Deploy

```bash
docker build -t sinapse-frr:local lab/
sudo containerlab deploy -t lab/topology.clab.yml
```

## Verify Manually

```bash
ssh readonly@172.20.20.11 'vtysh -c "show ip ospf neighbor"'
ssh readonly@172.20.20.11 'lldpctl -f json'
```

## Tear Down

```bash
sudo containerlab destroy -t lab/topology.clab.yml --cleanup
```
