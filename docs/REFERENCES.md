# Reference library

Links only. Do not copy manuals, training pages, or forum posts into this repo. Follow the company rule before sending a customer project or a tag export to an external service.

What the studio takes from these sources, with page-level links, is in [REQUIREMENTS.md](REQUIREMENTS.md).

| Resource | Link | Used for |
|---|---|---|
| Ignition 8.3 user manual | https://www.docs.inductiveautomation.com/docs/8.3 | Tag JSON, UDTs, import collision policy, `system.tag`, Edge limits, secrets, resource files |
| Inductive University | https://inductiveuniversity.com/ | Training. Not a requirement source |
| Ignition SDK | https://www.sdk-docs.inductiveautomation.com/ | Perspective `ViewConfig` fields |
| Inductive Automation Forum | https://forum.inductiveautomation.com/ | Only where IA staff confirm behavior |
| Cirrus Link documentation | https://docs.chariot.io/ | MQTT Transmission UDT settings, MQTT Engine definition handling |
| HiveMQ documentation | https://docs.hivemq.com/ | File RBAC hashed password format |
| Eclipse Sparkplug | https://sparkplug.eclipse.org/ | Topic namespace and identifier rules |
| OPC Foundation specifications | https://reference.opcfoundation.org/ | NodeId text form |
| React Flow | https://reactflow.dev/ | Topology editor, package `@xyflow/react` |
| FastAPI | https://fastapi.tiangolo.com/ | Backend version floor |
| Pydantic | https://docs.pydantic.dev/ | Model validation version floor |
| JSON Schema | https://json-schema.org/ | Draft 2020-12 |
| UPS vendor register maps and MIBs | [library/oem/ups.sources.json](../library/oem/ups.sources.json), also in the studio under **Device addresses > Where do I get the map or MIB?** | Official links per vendor (APC, Eaton, Vertiv, ABB, Mitsubishi, Riello, Socomec, CyberPower, Delta, Huawei, Toshiba). Download under each vendor's terms |
| RFC 1628, UPS-MIB | https://www.rfc-editor.org/rfc/rfc1628 | `UPS_SNMP_RFC1628` OIDs |
| RFC 5612 | https://www.rfc-editor.org/rfc/rfc5612 | Enterprise number 32473 for documentation, used by the test MIB |
| Ignition Gateway REST API | `http://127.0.0.1:18088/openapi.json` on the sandbox | Tags, projects, devices, trial routes the studio calls |
| Ignition Exchange | https://inductiveautomation.com/exchange/ | Community Perspective resources. Each has its own license; read it before importing |
| Docker Desktop | https://docs.docker.com/desktop/ | Installing and running the environment |
