# LLM Network Discovery

Read-only network discovery: log in to devices over SSH, walk LLDP/CDP and routing neighbours outward from a seed device, and build a topology map. An LLM then turns the collected data into a plain-language summary and flags likely misconfigurations. It never changes device configuration.

> **Status:** Planned. Nothing is built yet.

## Planned scope

- Seed-and-crawl discovery over SSH (Netmiko), parsing LLDP/CDP neighbours, interfaces and OSPF/BGP adjacencies
- A normalized graph of devices and links, exported as JSON and rendered as a diagram
- An LLM step that receives only the structured graph (no credentials or raw configs) and returns a summary plus findings, each pointing to the evidence it came from
- A Containerlab test topology (FRR or Arista cEOS) so anyone can reproduce it, with tests and CI
- Strictly read-only: an allow-list of `show` commands, enforced in code
