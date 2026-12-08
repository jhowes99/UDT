// Plain-language help: what each issue means, how to fix it, and links to the Ignition docs.

const ISSUE_HELP = {
  "parameter-not-bound": {
    title: "Address will never resolve",
    why: "The address has a {parameter} in it, but it is stored as plain text. Ignition only fills parameters in through a parameter binding, so every device made from this UDT reads the literal text and shows Bad quality. The sandbox simulator proved this.",
    fix: "Click Fix above. It changes how the address is stored, not what it says.",
  },
  "alarm-standard-missing": {
    title: "A standard alarm is missing",
    why: "The site standard says this point should raise an alarm, so an operator hears about it. Without it, nobody is told.",
    fix: "Click Add standard alarms & history. If this site really does not want it, change library/standards instead.",
  },
  "history-standard-missing": {
    title: "Some readings are not being recorded",
    why: "Without tag history there is no trend to look back at after a problem.",
    fix: "Click Add standard alarms & history.",
  },
  "history-provider-missing": {
    title: "History has nowhere to go",
    why: "History is turned on but the UDT has no HistoryProvider parameter to say which historian stores it.",
    fix: "Click Add standard alarms & history, or add a HistoryProvider parameter.",
  },
  "history-provider-unset": {
    title: "Pick your historian",
    why: "HistoryProvider is empty, so Ignition does not know where to store history yet.",
    fix: "Type the name of your gateway's historian in HistoryProvider, here or on each device.",
  },
  "alarm-limit-starting-value": {
    title: "Alarm limit is still the starting value",
    why: "The number came with the standard as a starting point. It is not a decision for your site.",
    fix: "Check the limit with your site's operations team and type the agreed number in Parameters, even if it is the same.",
  },
  "write-open": {
    title: "Anyone can change this value",
    why: "Ignition lets any screen or script write to a tag unless told otherwise. A wrong button or script could change a reading that should only come from the device.",
    fix: "Tick Read Only if nothing should write to it. If operators must write to it, set writePermissions to a security level in the Designer.",
  },
  "opc-path-missing": {
    title: "Reads from a device but has no address",
    why: "Without an OPC Item Path the tag never gets a value, and screens show bad quality.",
    fix: "Enter the address from the manufacturer's approved point list. Do not guess an address.",
  },
  "undeclared-parameter": {
    title: "Uses a {parameter} that is not defined",
    why: "Ignition only replaces braces it knows about. The text stays as typed, so the address or formula is wrong on every instance.",
    fix: "Add the parameter in the Parameters panel, or correct the spelling to match an existing one.",
  },
  "data-type": {
    title: "Unknown data type",
    why: "Ignition will not accept a data type it does not have, so the import fails for this member.",
    fix: "Pick a data type from the list.",
  },
  "value-source": {
    title: "Unknown value source",
    why: "Ignition will not accept this value source, so the import fails for this member.",
    fix: "Pick a value source from the list.",
  },
  "parameter-type": {
    title: "Parameter has an unknown data type",
    why: "Ignition will not accept the parameter, and anything that uses it breaks.",
    fix: "Set the parameter's data type to one Ignition supports, such as String or Int4.",
  },
  "missing-type": {
    title: "Points to a UDT that is not in this file",
    why: "The parent or nested UDT has to be imported first, or this definition cannot be built.",
    fix: "Export the missing UDT from the Designer along with this one, or change the Parent Data Type.",
  },
  "inheritance-cycle": {
    title: "Definitions inherit from each other in a loop",
    why: "A loop cannot be resolved, so none of the definitions in it can be used.",
    fix: "Change the Parent Data Type on one of them to break the loop.",
  },
  "history-unsupported": {
    title: "History cannot store this data type",
    why: "Tag history only records simple values. This member's history settings would be ignored or rejected.",
    fix: "Turn history off for this member, or change its data type.",
  },
  "alarm-unsupported": {
    title: "DataSet tags cannot have alarms",
    why: "Ignition does not evaluate alarms on DataSet tags, so the alarm never fires.",
    fix: "Move the alarm to a numeric or Boolean member.",
  },
  "edge-unsupported": {
    title: "Edge gateways cannot run query tags",
    why: "Query tags need a database connection, and Ignition Edge has none.",
    fix: "Use a different value source, or deploy this type to a Standard gateway.",
  },
};
const DOCS = "https://www.docs.inductiveautomation.com/docs/8.3/";
const ISSUE_DOCS = {
  "write-open": DOCS + "platform/tags/tag-properties/tag-security-properties",
  "opc-path-missing": DOCS + "ignition-modules/opc-ua/opc-ua-drivers/modbus/modbus-addressing",
  "undeclared-parameter": DOCS + "platform/tags/user-defined-types-udts/udt-parameters",
  "data-type": DOCS + "platform/tags/tag-data-types",
  "value-source": DOCS + "platform/tags/tag-properties",
  "parameter-type": DOCS + "platform/tags/user-defined-types-udts/udt-parameters",
  "missing-type": DOCS + "platform/tags/exporting-and-importing-tags",
  "inheritance-cycle": DOCS + "platform/tags/user-defined-types-udts",
  "history-unsupported": DOCS + "platform/tags/tag-properties",
  "alarm-unsupported": DOCS + "platform/tags/tag-properties/tag-alarm-properties",
  "edge-unsupported": DOCS + "other-editions/ignition-edge",
};
const RESOURCES = [
  { group: "Ignition in the data center", links: [
    ["Ignition for data centers", "https://page.inductiveautomation.com/industry/data-centers", "Inductive Automation's industry overview."],
    ["Data Center demo project", "https://demo.inductiveautomation.com/data/perspective/client/data-center-demo", "Live Perspective demo of a data center HMI."],
    ["DCIM software webinar", "https://inductiveautomation.com/resources/webinar/dcim-software-for-data-centers", "Full webinar on DCIM built on Ignition."],
    ["Data center energy management", "https://inductiveautomation.com/blog/data-center-energy-management-software", "Blog post on power and energy monitoring."],
    ["Ignition Exchange", "https://inductiveautomation.com/exchange/", "Search \"Data Center Industry Pack\" for the UPS and AHU UDTs with faceplates."],
  ]},
  { group: "Case studies", links: [
    ["Hyperscale SCADA and EPMS at Vantage", "https://inductiveautomation.com/resources/casestudy/enterprise-data-center-automation-software", "Enterprise data center automation."],
    ["Multi-site power monitoring", "https://inductiveautomation.com/resources/casestudy/multi-site-data-center-monitoring-system", "Several sites under one system."],
    ["Real-time monitoring at Aruba IT2", "https://inductiveautomation.com/resources/customerproject/data-center-monitoring-software-case-study", "Single campus SCADA."],
    ["Colocation monitoring", "https://inductiveautomation.com/resources/customerproject/scalable-critical-infrastructure-monitoring", "Scaling across colocation sites."],
  ]},
  { group: "UDTs and tags", links: [
    ["User Defined Types", DOCS + "platform/tags/user-defined-types-udts", "How definitions, instances, and inheritance work."],
    ["UDT parameters", DOCS + "platform/tags/user-defined-types-udts/udt-parameters", "The {braces} each instance fills in."],
    ["Tag properties", DOCS + "platform/tags/tag-properties", "Every property on a tag."],
    ["Tag data types", DOCS + "platform/tags/tag-data-types", "Int2, Float4, String, and the rest."],
    ["Quality codes", DOCS + "platform/tags/quality-codes-and-overlays", "What Good, Bad, and Error_* mean."],
    ["Exporting and importing tags", DOCS + "platform/tags/exporting-and-importing-tags", "The JSON this editor reads and writes."],
    ["Expression language", DOCS + "platform/expression-language-and-syntax", "Formulas for expression members."],
  ]},
  { group: "Device drivers", links: [
    ["Driver modules", DOCS + "getting-started/modules-overview/core-modules/opc-ua-module/driver-modules", "What Ignition talks to out of the box."],
    ["Modbus driver", DOCS + "ignition-modules/opc-ua/opc-ua-drivers/modbus", "UPS, PDU, and meter connections."],
    ["Modbus addressing", DOCS + "ignition-modules/opc-ua/opc-ua-drivers/modbus/modbus-addressing", "HR, HRF, HRS and the other designators."],
    ["Modbus address mapping", DOCS + "ignition-modules/opc-ua/opc-ua-drivers/modbus/modbus-address-mapping", "Mapping ranges per device. Not for strings."],
    ["Modbus addressing video", "https://inductiveuniversity.com/videos/modbus-addressing/8.3", "Inductive University lesson."],
    ["BACnet driver", DOCS + "ignition-modules/opc-ua/opc-ua-drivers/bacnet", "CRAH, CRAC, and BMS equipment."],
    ["Kymera SNMP driver", "https://www.kymerasystems.com/kymera-snmp-driver/", "Third-party module. Ignition has no built-in SNMP driver."],
  ]},
  { group: "Security and alarms", links: [
    ["Tag security properties", DOCS + "platform/tags/tag-properties/tag-security-properties", "Read Only and write permissions."],
    ["Tag read and write permissions video", "https://inductiveuniversity.com/videos/tag-read-and-write-permissions/8.3", "Inductive University lesson."],
    ["Security levels", DOCS + "platform/security/identity-provider-authentication-strategy/security-levels", "The levels permissions point to."],
    ["Tag alarm properties", DOCS + "platform/tags/tag-properties/tag-alarm-properties", "Setpoints, priorities, and notes."],
    ["Alarm notification", DOCS + "ignition-modules/alarm-notification", "Email, SMS, and pipelines."],
  ]},
  { group: "Gateways, MQTT, and the API", links: [
    ["Gateway API (OpenAPI)", DOCS + "platform/gateway/openapi", "The routes sandbox verify uses."],
    ["Ignition Edge", DOCS + "other-editions/ignition-edge", "What Edge gateways can and cannot run."],
    ["UDTs over MQTT Transmission", "https://docs.chariot.io/display/CLD83/User+Defined+Types+%28UDTs%29+within+Transmission", "Cirrus Link: publishing UDTs with Sparkplug."],
    ["Eclipse Sparkplug", "https://sparkplug.eclipse.org/", "The MQTT payload specification."],
    ["Inductive Automation forum", "https://forum.inductiveautomation.com/", "Community questions and answers."],
  ]},
];
const MATCH_HELP = {
  exact_match: "Matches the equipment definition point for point.",
  compatible_through_parameterization: "Matches once each site fills in its parameters.",
  compatible_through_manufacturer_mapping: "Has the right points, but their device addresses are not verified against a manufacturer point list yet.",
  compatible_through_approved_extension: "Matches, plus extra points that are on the approved extras list.",
  requires_new_inherited_definition: "Has extra points that are not approved. Make a new child definition instead of changing the approved one.",
  insufficient_information: "Not enough to tell what equipment this is. A matching name does not count as evidence.",
};
