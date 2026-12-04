# Data center library

This is the set another engineer imports. Everything in it is a **draft**. Nothing here is production-ready, because no person has approved a definition or signed off an address.

## UDTs

Import `udts/datacenter-all.json`, or open the studio and it loads that file. There are 74 types:

- `DataCenter/Common/Device` is the shared base (name, site, building, room, asset tag).
- Each equipment class has a protocol-neutral parent and a child per protocol: Modbus, BACnet, SNMP, MQTT, whichever that class uses.
- `UPS_SNMP_RFC1628` is the one child with real addresses. Its OIDs come from the public IETF UPS-MIB, RFC 1628.

Addresses on the other protocol children are empty parameters (`Addr_`, `Obj_`, `Oid_`). Fill them from the manufacturer's own register map, points list, or MIB. Do not invent them. `oem/ups.sources.json` is download links only.

Every member has a short documentation string for the Ignition tooltip. It describes the generic point. It is not a manufacturer definition.

Edit `tools/build_udt_library.py`, then run `python tools/build_udt_library.py`. Do not edit the generated JSON by hand.

## Equipment definitions

`equipment/datacenter/` is the point list the studio matches a UDT against. Names are the equipment itself, such as "UPS" and "Computer room air handler". Each file says which protocol children exist, and that no manufacturer addresses are included.

Approve one in the studio (Review & approve equipment definitions) only after a person has checked the points, data types, and units. The studio never approves a definition on its own.

`equipment/electrical.ups.base.json` is a small synthetic example used by tests. Its two addresses are not from a manufacturer. It is not part of the data center library.

## Faceplates

`faceplates/faceplate.datacenter.*.json` lists the points the monitoring view reads. The view itself is built in the studio with Export > Perspective faceplates: one view per class, parameter `tagPath`, no writes.

`faceplates/faceplate.ups.standard.json` belongs to the synthetic example above.

## Standards

`standards/datacenter.standards.json` is a starting set of alarms and history. Analog limits are starting values for a site to confirm. Status is draft.
