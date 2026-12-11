// The Learn page's lessons, glossary and guided tours. Plain data in strict JSON, so tests/test_pages.py can read it.
// In text, `code` is shown as code and **bold** as bold. Facts marked "proven" were found in the sandbox (see CLAUDE.md).

const MODULES = [
  {
    "id": "basics",
    "title": "UDT basics",
    "blurb": "What a UDT is, what is inside one, and how one UDT builds on another."
  },
  {
    "id": "params",
    "title": "Parameters and addressing",
    "blurb": "How one UDT serves many devices, and where every device address comes from."
  },
  {
    "id": "alarms",
    "title": "Alarms, history and standards",
    "blurb": "What should alarm, what should be logged, and how the studio checks it."
  },
  {
    "id": "proving",
    "title": "Proving it works",
    "blurb": "Verify & build, the sandbox, the simulators, fault checks, and the daily routine."
  },
  {
    "id": "releases",
    "title": "Mistakes found in real releases",
    "blurb": "Defects found in released artifacts in late 2026, how to spot each one, and the Release checks page that looks for them."
  }
];

const LESSONS = [
  {
    "id": "what-is-a-udt",
    "module": "basics",
    "title": "What a UDT is",
    "minutes": 4,
    "learn": [
      "The difference between a UDT definition and an instance",
      "Why a data center uses one UDT per kind of equipment",
      "How a type id is made from folders and a name"
    ],
    "body": [
      "A **UDT** (User Defined Type) is a template for one kind of equipment. Ignition calls it a Data Type. The template says which tags a UPS has, such as input voltage, load and battery runtime, what type each one is, and where its value comes from.",
      "A **definition** is the template. An **instance** is one real device made from it. A site with forty UPS units has one UPS definition and forty instances. Each instance gets every member of the definition, so an instance named `UPS_A1` has tags like `UPS_A1/Input/VoltageL1`.",
      "The payoff is consistency. Fix or extend the definition once and every instance follows. Screens, alarms and reports can be built once for the UDT and reused for every device of that kind.",
      "Definitions live in Ignition's `_types_` folder. The studio names each one by its **type id**: the folder path under `_types_` plus its name, for example `DataCenter/Electrical/UPS/UPS_Modbus`."
    ],
    "live": "udt-card",
    "try": [
      { "label": "Tour the studio screen", "tour": "studio" }
    ],
    "watch": [
      "A UDT describes a kind of equipment, not a particular model's register map. Model-specific addresses come later, in a child UDT or on the instance.",
      "The studio edits definitions. It never writes to a production gateway."
    ],
    "quiz": [
      {
        "q": "A site has 12 identical CRAH units. How many CRAH UDT definitions does it need?",
        "options": ["One, with 12 instances", "12, one per unit", "None, tags are made by hand"],
        "answer": 0,
        "why": "One definition is the template. Each of the 12 units is an instance of it."
      },
      {
        "q": "Which of these is a type id?",
        "options": ["UPS_A1/Input/VoltageL1", "DataCenter/Electrical/UPS/UPS_Modbus", "[default]UPS_A1"],
        "answer": 1,
        "why": "A type id is the folder path under _types_ plus the name. The first is an instance's tag path."
      }
    ]
  },
  {
    "id": "members",
    "module": "basics",
    "title": "Members, data types and value sources",
    "minutes": 5,
    "learn": [
      "What a member is",
      "The data types you will meet",
      "The value sources: opc, memory, expr, reference, derived, db"
    ],
    "body": [
      "Each tag inside a UDT is a **member**. Members can sit in folders, such as `Input/VoltageL1` or `Battery/RuntimeMinutes`, which keeps a big UDT readable.",
      "Every member has a **data type**. `Float4` and `Float8` hold decimals, `Int2` and `Int4` whole numbers, `Boolean` on or off, and `String` text.",
      "Every member also has a **value source**, which says where its value comes from. `opc` reads from a device through a driver. `memory` is stored in Ignition. `expr` is calculated with Ignition's expression language. `reference` copies another tag. `derived` copies another tag with a conversion. `db` runs a SQL query.",
      "Most equipment points are `opc`. A few are `expr`: for example `CommOK` is `isGood({[.]Input/VoltageL1})`, which is true while the voltage reads with Good quality. `[.]` means \"this instance\", so the formula works for every instance."
    ],
    "live": "value-sources",
    "try": [
      { "label": "Open UPS_Modbus in the studio", "href": "/?udt=DataCenter/Electrical/UPS/UPS_Modbus" }
    ],
    "watch": [
      "Equipment points should be Read Only. The studio flags a member that anyone could write to from a screen or script.",
      "A db member needs a database connection, which Ignition Edge does not have. The studio flags it."
    ],
    "quiz": [
      {
        "q": "Where does an opc member get its value?",
        "options": ["From a device, through a driver", "From a SQL query", "It is stored in Ignition"],
        "answer": 0,
        "why": "opc reads a device address through the OPC server and a driver such as Modbus or BACnet."
      },
      {
        "q": "CommOK is isGood({[.]Input/VoltageL1}). What value source is it?",
        "options": ["memory", "expr", "reference"],
        "answer": 1,
        "why": "It is a formula in the expression language, so its value source is expr."
      }
    ]
  },
  {
    "id": "inheritance",
    "module": "basics",
    "title": "Inheritance: one family per kind of equipment",
    "minutes": 5,
    "learn": [
      "What a parent and a child UDT are",
      "How this library is layered: Device, then the class, then the protocol",
      "What inherited and overridden members are"
    ],
    "body": [
      "A UDT can inherit from another. The child gets every member and parameter of its parent, then adds or changes what it needs.",
      "This library uses three layers. `Device` has what every device has, such as `CommOK` and `AlarmSummary`. A class such as `UPS` adds the point list of a UPS, with no device addresses. A protocol child such as `UPS_Modbus` or `UPS_SNMP` turns those points into reads from a real device.",
      "When a child redefines a member it already got from its parent, that is an **override**. `UPS_Modbus` overrides the UPS members to make them opc reads. Everything it does not override still comes from the parent.",
      "An OEM model can then be a child of the protocol UDT. It sets the model's addresses once as parameter defaults, so every instance of that model inherits them."
    ],
    "live": "family",
    "try": [
      { "label": "Tour the studio screen", "tour": "studio" }
    ],
    "watch": [
      "Change an approved definition with care: every child and every instance gets the change. Add a child instead when one model needs something extra.",
      "The studio refuses a parent that would make a loop, for example A inherits B and B inherits A."
    ],
    "quiz": [
      {
        "q": "Where should the Modbus register addresses for one OEM's UPS model be set?",
        "options": ["On the UPS class UDT", "On an OEM child of UPS_Modbus, as parameter defaults", "Typed into each member of UPS"],
        "answer": 1,
        "why": "The class stays protocol neutral. The OEM child sets the model's addresses once, and every instance of that model inherits them."
      }
    ]
  },
  {
    "id": "native-json",
    "module": "basics",
    "title": "What the Designer sees: the native JSON",
    "minutes": 4,
    "learn": [
      "That a UDT is just JSON",
      "The properties you will see most",
      "Why the studio keeps properties it does not know"
    ],
    "body": [
      "When you export tags from the Designer you get JSON. The studio reads and writes exactly that JSON, so anything it makes can be imported in the Designer: Tag Browser, UDT Definitions, right-click, Import Tags.",
      "A definition has `tagType` `UdtType`. A child names its parent in `typeId`. Members are in `tags`. Each member has `name`, `tagType` (usually `AtomicTag`), `dataType`, `valueSource`, and for an opc member `opcItemPath` and `opcServer`.",
      "The studio keeps every property it does not understand exactly as it was. An export goes back out with nothing lost.",
      "The **Native JSON** tab at the bottom of the studio shows this JSON for the UDT you have open."
    ],
    "live": "member-json",
    "try": [
      { "label": "See the Native JSON in the studio", "tour": "studio", "step": "native" }
    ],
    "watch": [
      "Do not edit the library JSON in library/udts by hand. It is generated by tools/build_udt_library.py: change the generator and run it."
    ],
    "quiz": [
      {
        "q": "In the JSON, how does a child UDT name its parent?",
        "options": ["parent", "typeId", "inherits"],
        "answer": 1,
        "why": "A UdtType with a typeId inherits from the definition that typeId names."
      }
    ]
  },
  {
    "id": "parameters",
    "module": "params",
    "title": "Parameters: one UDT, many devices",
    "minutes": 4,
    "learn": [
      "What a UDT parameter is",
      "How an instance fills parameters in",
      "Which parameters this library uses"
    ],
    "body": [
      "A **parameter** is a value each instance fills in. A member uses it by writing its name in braces, such as `{DeviceName}`. When Ignition runs the instance, it puts the instance's value there.",
      "Parameters are inherited like members. `Device` declares `DeviceName`, `Site`, `Building`, `Room` and `AssetTag`. `UPS_Modbus` adds `OPCServer` and one `Addr_` parameter per point, such as `Addr_Input_VoltageL1`.",
      "A parameter has a default. An instance or a child UDT can change it. This is how an OEM child sets a model's addresses once."
    ],
    "live": "parameters",
    "try": [
      { "label": "Find the parameters in the studio", "tour": "addresses" }
    ],
    "watch": [
      "Use String parameters for limits such as an alarm setpoint. Proven in the sandbox: a Float4 parameter comes back as Integer.",
      "A member that uses {Something} that no parameter declares is flagged by the studio."
    ],
    "quiz": [
      {
        "q": "An instance named UPS_A1 has DeviceName = UPS_A1_PLC. What does ns=1;s=[{DeviceName}]HRF1 read?",
        "options": ["ns=1;s=[UPS_A1_PLC]HRF1", "ns=1;s=[DeviceName]HRF1", "Nothing, braces are not allowed"],
        "answer": 0,
        "why": "Ignition puts the instance's parameter value where the braces are."
      }
    ]
  },
  {
    "id": "bindings",
    "module": "params",
    "title": "Bindings: why plain text reads Bad",
    "minutes": 4,
    "learn": [
      "The difference between text and a parameter binding",
      "The binding form Ignition 8.3 needs",
      "What the studio fixes for you"
    ],
    "body": [
      "In the Designer you type `ns=1;s=[{DeviceName}]{Addr_Input_VoltageL1}` and it looks like text. In the JSON it must be a **binding**: `{\"bindType\":\"parameter\",\"binding\":\"ns=1;s=[{DeviceName}]{Addr_Input_VoltageL1}\"}`.",
      "This was proven in the sandbox: a `{Param}` written as plain text in `opcItemPath`, `sourceTagPath` or `opcServer` is not filled in, and the member reads Bad quality.",
      "The studio shows a binding as plain text so it is easy to read, keeps it as a binding in the JSON, and turns plain text into a binding when it loads or imports a UDT. The `parameter-not-bound` issue flags any that are left.",
      "An alarm setpoint taken from a parameter is different again. It must be an expression binding: `{\"bindType\":\"Expression\",\"value\":\"{AlmLoadHighPct}\"}`. The alarms lesson shows it."
    ],
    "live": "binding",
    "try": [
      { "label": "See the address column in the studio", "tour": "addresses" }
    ],
    "watch": [
      "If every member of a new UDT reads Bad in the sandbox, look at the JSON first: plain text where a binding should be is the usual cause."
    ],
    "quiz": [
      {
        "q": "opcItemPath is the plain string \"ns=1;s=[{DeviceName}]HRF1\" in the JSON. What happens in Ignition 8.3.6?",
        "options": ["It reads fine", "The parameter is not filled in and the member reads Bad", "Ignition refuses the import"],
        "answer": 1,
        "why": "Proven in the sandbox: it must be a parameter binding, or the member reads Bad quality."
      }
    ]
  },
  {
    "id": "protocols",
    "module": "params",
    "title": "Addresses for each protocol",
    "minutes": 6,
    "learn": [
      "What an address looks like for Modbus, BACnet and SNMP",
      "What the OPCServer parameter is for",
      "Why each protocol has its own child UDT"
    ],
    "body": [
      "An opc member has two halves. `opcServer` says which OPC UA server to ask, and `opcItemPath` says which item on it. In this library `opcServer` is bound to the `OPCServer` parameter, whose default is Ignition's own server. A site with a third-party OPC UA server sets the parameter instead of editing every member.",
      "For **Modbus** the item path names the device connection and a Modbus address, such as a holding register read as a float. The `Addr_` parameters hold that address. A unit id goes in front when the register map needs one.",
      "For **BACnet** the item path names an object and property. Proven by browsing the sandbox's BACnet driver: `AnalogValue<n>.Present_Value` and `BinaryValue<n>.Present_Value`.",
      "For **SNMP** Ignition has no built-in driver, so the SNMP UDTs depend on a third-party module and an OID per point, read from the vendor's MIB.",
      "Each UDT's own description, shown below from the library, says exactly what its parameters expect."
    ],
    "live": "protocols",
    "try": [
      { "label": "Tour the address tools", "tour": "addresses" }
    ],
    "watch": [
      "Never guess an address, an OID or an OPC path. An unknown value stays empty, and an empty Addr_ parameter leaves its member Bad, which is honest.",
      "The BACnet driver does not show character-string objects, so text points such as the model name read the device object's own properties."
    ],
    "quiz": [
      {
        "q": "A site reads its UPS units through a third-party OPC UA server. What do you change?",
        "options": ["Every member's opcServer", "The OPCServer parameter on the instances or an OEM child", "Nothing, it cannot work"],
        "answer": 1,
        "why": "opcServer is bound to {OPCServer}. Proven in the sandbox: 434 of 434 points read Good through an OPC UA simulator with OPCServer switched per instance."
      }
    ]
  },
  {
    "id": "provenance",
    "module": "params",
    "title": "Where every address comes from, and sign-off",
    "minutes": 4,
    "learn": [
      "Why every address needs a source document",
      "The three states: empty, not signed off, signed off",
      "Who can sign off"
    ],
    "body": [
      "A wrong address reads the wrong value, and a wrong value on a UPS or a chiller can mislead the people running the room. So every address in the studio carries where it came from: the manufacturer's register map, MIB or points list, the document name and the page.",
      "You can read the document with OCR from **Tools > Device addresses**, or type the value together with the document's name. Either way the address is saved as **not signed off**.",
      "Only a named person signs an address off, after checking it against the document. The studio records who, when and why. Nothing can sign off for them, including automated tools.",
      "Until every address is signed off and the equipment definition is approved, nothing is production-ready. Today nothing is."
    ],
    "live": "address-status",
    "try": [
      { "label": "Tour the address tools", "tour": "addresses" }
    ],
    "watch": [
      "Demonstration values from the simulators prove that Ignition reads an address through the UDT. They say nothing about a real device's register map."
    ],
    "quiz": [
      {
        "q": "OCR read 40 addresses from a register map. What state are they in?",
        "options": ["Signed off", "Not signed off, until a person checks them against the document", "Approved"],
        "answer": 1,
        "why": "Every address stays not signed off until a named person checks it and signs."
      }
    ]
  },
  {
    "id": "alarms",
    "module": "alarms",
    "title": "Alarms in a UDT",
    "minutes": 5,
    "learn": [
      "What an alarm on a member is",
      "Fixed setpoints and setpoints from parameters",
      "The expression binding a parameter setpoint needs"
    ],
    "body": [
      "An alarm lives on a member. It has a name, a mode such as `Equality`, `AboveValue` or `BelowValue`, a setpoint and a priority. Every instance gets the alarm.",
      "A status point uses a fixed setpoint: `On battery` is active when `Status/OnBattery` equals 1.",
      "An analog limit should differ by site, so it comes from a parameter. `Load high` on `Output/LoadPercent` is `AboveValue` with its setpoint from the `AlmLoadHighPct` parameter.",
      "Proven in the sandbox: a setpoint from a parameter must be `{\"bindType\":\"Expression\",\"value\":\"{AlmLoadHighPct}\"}`. With a parameter binding the alarm is dropped. And the parameter is a String, because a Float4 parameter comes back as Integer."
    ],
    "live": "standard-alarms",
    "try": [
      { "label": "Find Add standard alarms in the studio", "tour": "studio", "step": "tools" }
    ],
    "watch": [
      "Starting values for limits are only a start. The studio flags every limit still at its starting value until the site confirms it.",
      "Priorities in the standards file are suggestions for review, not site policy."
    ],
    "quiz": [
      {
        "q": "Which setpoint JSON works for a limit taken from the AlmRuntimeLowMin parameter?",
        "options": ["{\"bindType\":\"parameter\",\"binding\":\"{AlmRuntimeLowMin}\"}", "{\"bindType\":\"Expression\",\"value\":\"{AlmRuntimeLowMin}\"}", "\"{AlmRuntimeLowMin}\""],
        "answer": 1,
        "why": "Proven in the sandbox: an alarm setpoint from a parameter must be an Expression binding."
      }
    ]
  },
  {
    "id": "history",
    "module": "alarms",
    "title": "History: what gets logged",
    "minutes": 3,
    "learn": [
      "What tag history is",
      "Which members the standard logs",
      "Why the history provider is a parameter"
    ],
    "body": [
      "With **history** turned on, Ignition stores a member's values over time so trends and reports can show them.",
      "The standard turns history on for numbers and booleans, and skips the `Info` folder, because a serial number does not need a trend.",
      "Where history is stored differs by site, so `historyProvider` is bound to a `HistoryProvider` parameter rather than typed into each member."
    ],
    "live": "standard-history",
    "try": [
      { "label": "Tour the studio screen", "tour": "studio" }
    ],
    "watch": [
      "History has not been proven against a database in the sandbox yet. It is on the roadmap."
    ],
    "quiz": [
      {
        "q": "Why is Info/SerialNumber not logged by the standard?",
        "options": ["It changes too fast", "A text value that never changes needs no trend", "SNMP cannot log"],
        "answer": 1,
        "why": "The standard skips the Info folder: those points are identity, not measurements."
      }
    ]
  },
  {
    "id": "standards",
    "module": "alarms",
    "title": "Standards and the Issues tab",
    "minutes": 4,
    "learn": [
      "What the standards file holds",
      "How the studio applies it",
      "How to read an issue: what, why, fix"
    ],
    "body": [
      "`library/standards/datacenter.standards.json` says, for each kind of equipment, which members should alarm and how, and which should keep history. It is a draft: starting points for review, not site policy.",
      "**Tools > Add standard alarms & history** writes them into the UDT you have open. You can undo it.",
      "The **Issues** tab lists what the studio's checks found on the open UDT. Each issue says what is wrong, why it matters and how to fix it, with a link to Ignition's documentation. Click one to jump to its row.",
      "An `error` must be fixed before production. A `warning` deserves a look and may be fine. The checks are the studio's own; only the sandbox proves what Ignition does."
    ],
    "live": "issues",
    "try": [
      { "label": "Tour the Issues tab", "tour": "studio", "step": "issues" }
    ],
    "watch": [
      "A clean Issues tab is not the same as working. Prove it in the sandbox too."
    ],
    "quiz": [
      {
        "q": "The Issues tab is empty for a new UDT. Is it ready for production?",
        "options": ["Yes", "No: it still needs the sandbox, approval of the definition, and signed-off addresses"],
        "answer": 1,
        "why": "The studio's checks are one step. Production also needs a named person's approval and sign-off."
      }
    ]
  },
  {
    "id": "verify-build",
    "module": "proving",
    "title": "Verify & build and the sandbox",
    "minutes": 5,
    "learn": [
      "What Verify & build checks",
      "What the sandbox is",
      "What the evidence package is for"
    ],
    "body": [
      "The **sandbox** is a private Ignition 8.3.6 gateway in Docker on your PC, in trial mode. It is the only gateway the studio talks to. Nothing reaches production from here.",
      "**Verify & build** runs the studio's checks, then imports the UDT into the sandbox and reads it back. A pass means Ignition kept it exactly as built: 0 differences.",
      "Every build, even a failed one, writes an **evidence package**: the files, checksums and every check's result. Reviewers and QA use it to see what was proven.",
      "If the sandbox trial has run out, device reads and scripts stop. The studio restarts the trial before a check. Restarting the container does not."
    ],
    "live": "bench:build",
    "try": [
      { "label": "Tour the test bench", "tour": "bench" }
    ],
    "watch": [
      "A passing unit test is not a gateway test. If something was not run against the sandbox, say so in the pull request."
    ],
    "quiz": [
      {
        "q": "Verify & build passed with 0 differences. What has been proven?",
        "options": ["That the UDT is production-ready", "That Ignition 8.3.6 imported it and gave it back unchanged", "That the addresses are right"],
        "answer": 1,
        "why": "The sandbox import proves Ignition keeps the UDT as built, nothing more."
      }
    ]
  },
  {
    "id": "simulators",
    "module": "proving",
    "title": "Simulators: proving the addresses are read",
    "minutes": 5,
    "learn": [
      "What the three simulators are",
      "What a simulator proof shows",
      "What DEMONSTRATION data means"
    ],
    "body": [
      "Three simulators run next to the sandbox: `sim-modbus`, `sim-bacnet` and `sim-opcua`. They are read-only and only the sandbox can reach them.",
      "A **simulator proof** gives every address parameter a demonstration address and value, loads them into the simulator that speaks the UDT's protocol, makes a test instance in the sandbox, and checks every member reads Good with the expected value.",
      "**Through OPC UA** serves the same points from `sim-opcua` and switches the test instance's `OPCServer`, which proves the OPCServer binding too.",
      "The values are DEMONSTRATION data. They prove that Ignition reads these addresses through the UDT. They say nothing about any real device's register map."
    ],
    "live": "bench:sim",
    "try": [
      { "label": "Tour the test bench", "tour": "bench" }
    ],
    "watch": [
      "Text members on BACnet read the device object's own properties, because the driver does not show character-string objects."
    ],
    "quiz": [
      {
        "q": "UPS_Modbus read 33 of 33 points Good from sim-modbus. Which is true?",
        "options": ["The real UPS register map is right", "Ignition reads every address through the UDT", "The UDT is approved"],
        "answer": 1,
        "why": "The simulator proof is about the UDT and Ignition, with demonstration data."
      }
    ]
  },
  {
    "id": "faults",
    "module": "proving",
    "title": "Fault checks: does the UDT notice a broken device?",
    "minutes": 4,
    "learn": [
      "Why a UDT must show when a device stops answering",
      "The five scenarios",
      "What CommOK is for"
    ],
    "body": [
      "A device that stops answering must not look healthy. Its members should go Bad and `CommOK` should go false, so alarms and screens show it.",
      "The fault checks run two instances, on unit 0 and unit 2 of `sim-modbus`, then make the simulator misbehave: unit 2 answers with an exception, unit 2 stops answering, every answer is late, and the connection drops. After each fault it goes back to normal and every member must read Good again.",
      "Proven in the sandbox: with unit 2 silent, unit 0 on the same connection stayed Good. All 18 Modbus UDTs passed 90 of 90 scenarios."
    ],
    "live": "bench:faults",
    "try": [
      { "label": "Tour the test bench", "tour": "bench" }
    ],
    "watch": [
      "Leave the simulator in a fault on purpose from Tools > Prove addresses to see how a faceplate looks with a dead device. Set it back to normal afterwards."
    ],
    "quiz": [
      {
        "q": "Every answer from the device arrives 5 seconds late and the driver waits 2. What should the UDT show?",
        "options": ["Good values, just late", "Members Bad and CommOK false"],
        "answer": 1,
        "why": "Late answers are timeouts to the driver, so the device must look down."
      }
    ]
  },
  {
    "id": "workflow",
    "module": "proving",
    "title": "The daily routine and the rules of the road",
    "minutes": 5,
    "learn": [
      "The path from Central baseline to release",
      "Where the studio fits and where it stops",
      "The rules that keep it safe"
    ],
    "body": [
      "1. Start from the authorized Central baseline. The local cache is not authoritative.",
      "2. Build in the studio: make or change UDTs, compare with the original under **Changes**.",
      "3. Verify locally: work through the Issues tab, run Verify & build, and use the test bench for the sandbox checks.",
      "4. Hand off through the existing GitHub branches and pull requests, with the evidence package. Formal QA and Central testing follow.",
      "5. Release through the existing controls, including Copia where it applies. Refresh the cache for the next task."
    ],
    "live": "rules",
    "try": [
      { "label": "Tour the studio screen", "tour": "studio" },
      { "label": "Open the test bench", "href": "/test.html" }
    ],
    "watch": [
      "The studio commits to the branch that is checked out and never pushes. A person runs git push.",
      "Local sandbox results add to Central acceptance testing. They do not replace it."
    ],
    "quiz": [
      {
        "q": "Who signs off a device address?",
        "options": ["The studio, after OCR", "A named person, through the UI", "CI, when the tests pass"],
        "answer": 1,
        "why": "Only a named person approves definitions or signs off addresses."
      }
    ]
  },
  {
    "id": "nested-self",
    "module": "releases",
    "title": "A UDT nested in itself",
    "minutes": 4,
    "learn": [
      "What a nested UDT instance is",
      "Three ways a UDT ends up inside itself",
      "How the studio flags it"
    ],
    "body": [
      "A UDT can hold an instance of another UDT as a member. A PSK UDT holds breaker instances; a breaker holds a PQM. That is normal.",
      "It breaks when the chain comes back to where it started. Ignition cannot build a type that includes itself, so instances fail or show errors.",
      "It happens three ways: **directly** (a UPS UDT with a member that is a UPS), **through another UDT** (A holds a B, and B holds an A), or **through a parent** (a parent holds an instance of its own child, and the child inherits that member).",
      "A real case: a UPS UDT in a released EPMS_MISC library held an instance of its own type. It was found when that release was integrated in December 2026. The studio now raises `nested-self` as a blocking issue, naming the chain, for example `UPS > Bypass is a UPS`."
    ],
    "live": "release-rules",
    "try": [
      {
        "label": "Open the Release checks page",
        "href": "/release.html"
      }
    ],
    "watch": [
      "A nested-self issue blocks Verify & build. Fix the member's type, do not hide the issue.",
      "A new UDT copied from one with this problem copies the problem too. Check the source before you copy it."
    ],
    "quiz": [
      {
        "q": "A Breaker UDT inherits from Device, and Device holds an instance of Breaker. What happens?",
        "options": [
          "Nothing, inheritance and nesting are separate",
          "Breaker contains itself through its parent, and the studio flags nested-self",
          "Only Device is affected"
        ],
        "answer": 1,
        "why": "Breaker inherits the nested member, so a Breaker holds a Breaker."
      }
    ]
  },
  {
    "id": "memory-vs-device",
    "module": "releases",
    "title": "Memory tags where the device should answer",
    "minutes": 5,
    "learn": [
      "Why a memory tag can look right and be wrong",
      "Fixed Summary_Alert values",
      "Why these are warnings, not errors"
    ],
    "body": [
      "A memory tag holds whatever value it was saved with. It never reads the device. In a backup it looks just like a real reading.",
      "A real case: in one released skid backup, breaker and switch positions inside the breaker instances were memory tags. The screens showed a position, but it was the saved one, not the breaker's.",
      "The studio raises `memory-device-point` when a UDT that reads its device over OPC has a memory member whose name looks like a device point: Position, Present, Closed, Tripped or Withdrawn. It checks instance overrides too.",
      "`Summary_Alert` should roll up the device's own alarms. Saved as a fixed `True` or `False`, it is always on or never on. The studio raises `summary-alert-constant`.",
      "A base UDT whose members are all memory placeholders is fine. A protocol child replaces them with device reads, so the check skips UDTs that read nothing from a device."
    ],
    "live": "release-rules",
    "try": [
      {
        "label": "Run the clean release check on the working copy",
        "href": "/release.html"
      }
    ],
    "watch": [
      "These checks go by name, and a name is a hint, not proof. Read the member before you change it.",
      "Fixing a memory position to OPC needs the device's real address from a named document. Never guess one."
    ],
    "quiz": [
      {
        "q": "Why is a memory tag for Breaker Position hard to spot?",
        "options": [
          "It shows Bad quality",
          "It shows a believable value: the one it was saved with",
          "Ignition refuses to import it"
        ],
        "answer": 1,
        "why": "A memory tag keeps its saved value, so the screen looks normal while the breaker is never read."
      }
    ]
  },
  {
    "id": "saved-values",
    "module": "releases",
    "title": "Saved values that bite after a restore",
    "minutes": 4,
    "learn": [
      "Command points saved as 1",
      "A space at the end of a name",
      "References to a member that is not there"
    ],
    "body": [
      "A command point such as `CMD_SE_A` works by change: the button writes 1 and a script runs. If the backup saved it as 1, the first press changes nothing and the action never runs. The studio raises `command-saved-on`. Save command points as 0, and have the button write 0 and then 1.",
      "A name with a space at the end, such as `ERMS_Active `, looks the same on screen. Every reference uses the name without the space and finds nothing. The studio raises `name-whitespace` as an error.",
      "An expression or alarm can refer to another member with `{[.]Path}`. If that member is missing, the tag reads Bad quality and an alarm bound to it never fires. A real case: alarms bound to `Setpoint_Alt` in an Alarm_Control that did not have it. The studio raises `reference-missing`, and follows the path into nested UDTs."
    ],
    "live": "release-rules",
    "try": [
      {
        "label": "Open the Release checks page",
        "href": "/release.html"
      }
    ],
    "watch": [
      "Once a missing reference is fixed, the alarm can start firing. Tell the people who watch that alarm before you release the fix.",
      "Restore a corrected backup on a clean gateway and press every command button once."
    ],
    "quiz": [
      {
        "q": "A backup saved CMD_Reset as 1. What does the first press of its button do?",
        "options": [
          "Runs the reset",
          "Nothing, because the value does not change",
          "Resets twice"
        ],
        "answer": 1,
        "why": "The script runs on a change. Writing 1 over a saved 1 is not a change."
      }
    ]
  },
  {
    "id": "release-review",
    "module": "releases",
    "title": "Reviewing a release before Copia",
    "minutes": 6,
    "learn": [
      "The five release checks",
      "How a points list check works",
      "How a pipeline can run the same check"
    ],
    "body": [
      "The **Release checks** page (☰ menu, Review) reads an export or a gateway backup. It never contacts a gateway. From a backup it opens the UDTs, the tags, the device connections and the user names. It never reads passwords.",
      "**Clean release**: UDTs no instance uses, device connections no tag names or that look like simulators, every user account, secret-looking values, and the checks from the last three lessons.",
      "**Points list**: a vendor list against one UDT, point by point: register, data type, and points the vendor marks not available (often `E`). A point that is not available stays unmapped. Never point it at a placeholder register.",
      "**Compare A and B**: the addresses, sources and parameters of two releases, for example a skid against the one that already has the fixes. Names that should differ, such as RSB-01 and RSB-02, can be mapped first.",
      "**Alarms** lists every alarm, or what changed from before to after. **Parent types** checks each UDT's parent against a parent type table, including a chain such as `Base > Profile > Device`.",
      "A pipeline can run the clean check: `python -m dcstudio.cli release check file.gwbk`. It exits 1 when there is something for a person to look at."
    ],
    "live": "release-page",
    "try": [
      {
        "label": "Open the Release checks page",
        "href": "/release.html"
      }
    ],
    "watch": [
      "Every finding is a question for a person. Nothing on the page signs anything off.",
      "A points list is the document an address comes from. Record it on the story with the check table."
    ],
    "quiz": [
      {
        "q": "The vendor's list marks KFactor_A as E. What should the UDT do?",
        "options": [
          "Map it to the next free register",
          "Leave it unmapped and say it is not available",
          "Copy the address from another vendor"
        ],
        "answer": 1,
        "why": "An unknown value stays unknown. The points list check flags a point that is mapped but not available."
      },
      {
        "q": "Which file does the clean release check never read from a backup?",
        "options": [
          "The UDT definitions",
          "The device connection names",
          "The users' passwords"
        ],
        "answer": 2,
        "why": "Only user names and roles are read. Password fields are never read."
      }
    ]
  }
];

const GLOSSARY = [
  ["UDT", "User Defined Type. A template for one kind of equipment. Ignition calls it a Data Type."],
  ["Definition", "The template itself, in the _types_ folder."],
  ["Instance", "One real device made from a definition. It gets every member."],
  ["Type id", "The folder path under _types_ plus the name, for example DataCenter/Electrical/UPS/UPS_Modbus."],
  ["Member", "One tag inside a UDT, such as Input/VoltageL1."],
  ["Value source", "Where a member's value comes from: opc, memory, expr, reference, derived or db."],
  ["Parameter", "A value each instance fills in, used as {Name} in members."],
  ["Binding", "A JSON object that tells Ignition to fill in parameters, for example bindType parameter or Expression."],
  ["Parent / child", "A child UDT inherits every member and parameter of its parent."],
  ["Override", "A child or instance changing something it inherited."],
  ["Quality", "Whether a value can be trusted. Good, or Bad and its reasons."],
  ["OPC item path", "The address of one value on an OPC UA server."],
  ["Addr_ parameter", "In this library, the parameter that holds one point's device address."],
  ["Sandbox", "The private Ignition 8.3.6 gateway in Docker on your PC. The only gateway the studio talks to."],
  ["Simulator", "A read-only fake device next to the sandbox, serving DEMONSTRATION values."],
  ["Evidence package", "What Verify & build wrote: files, checksums and every check's result."],
  ["Sign-off", "A named person confirming an address against its source document."],
  ["Approval", "A named person accepting an equipment definition."],
  ["Central", "The authorized source of baselines. The studio starts from it and hands back to it."]
];

// Guided tours. Each step points at an element id on its page. "do" runs first, actions separated by ";":
// select:<type id>, pane:<name>, foot:<name>, open:<id>, close:<id>, cell:<type id>|<check>.
const TOURS = [
  {
    "id": "studio",
    "title": "The studio screen",
    "page": "/",
    "steps": [
      { "id": "tree", "target": "tree", "do": "select:DataCenter/Electrical/UPS/UPS_Modbus", "title": "The library", "text": "Every UDT definition, in its folders. The folder path plus the name is the type id. Type in the box above to filter, for example modbus." },
      { "id": "path", "target": "tagPath", "title": "Where it lives in Ignition", "text": "The full path of this definition in Ignition's _types_ folder." },
      { "id": "family", "target": "crumbs", "title": "Its family", "text": "The parents this UDT inherits from: Device, then UPS, then UPS_Modbus. Click one to open it." },
      { "id": "doc", "target": "typeDoc", "title": "What it is for", "text": "The UDT's own description. For a protocol UDT it says what each Addr_ parameter expects." },
      { "id": "members", "target": "membersHead", "title": "Members", "text": "Every tag in the UDT. Hover a column heading for what it means. Grey rows are inherited from a parent." },
      { "id": "inherited", "target": "showInherited", "title": "Inherited members", "text": "Untick to see only what this UDT adds or overrides." },
      { "id": "params", "target": "pane-params", "do": "pane:params", "title": "Parameters", "text": "The values each instance fills in, such as DeviceName and the Addr_ parameters." },
      { "id": "issues", "target": "pane-issues", "do": "pane:issues", "title": "Issues", "text": "What the studio's checks found, why it matters and how to fix it. Click an issue to jump to its row." },
      { "id": "match", "target": "pane-match", "do": "pane:match", "title": "Equipment", "text": "How this UDT compares with the equipment definitions. Only a named person approves one." },
      { "id": "tools", "target": "toolsMenu", "do": "open:toolsMenu", "title": "Tools", "text": "Device addresses with their sources, the simulator proof, standard alarms and history, and tags from a device list." },
      { "id": "build", "target": "buildBtn", "do": "close:toolsMenu", "title": "Verify & build", "text": "Runs every check, proves the UDT in the sandbox, and writes the evidence package. Ctrl+Enter does the same." },
      { "id": "native", "target": "native", "do": "foot:native", "title": "Native JSON", "text": "Exactly the JSON the Designer imports. Bindings show here as bindType objects." },
      { "id": "menu", "target": "mainMenu", "title": "The menu", "text": "Save, undo, Changes, exports for the Designer, Evidence, the Test bench and the Learn page." },
      { "id": "palette", "target": "paletteBtn", "title": "Go to", "text": "Ctrl+K jumps to any UDT or runs a command. That is the whole screen." }
    ]
  },
  {
    "id": "addresses",
    "title": "Parameters and addresses",
    "page": "/",
    "steps": [
      { "id": "pick", "target": "tree", "do": "select:DataCenter/Electrical/UPS/UPS_Modbus", "title": "A protocol UDT", "text": "UPS_Modbus turns the UPS point list into Modbus reads." },
      { "id": "params", "target": "params", "do": "pane:params", "title": "Addr_ parameters", "text": "One Addr_ parameter per point. Empty means not known yet, and the member reads Bad until it is filled in." },
      { "id": "column", "target": "membersHead", "title": "The address column", "text": "Each opc member's address uses {DeviceName} and its Addr_ parameter. The studio shows the binding as text and keeps it as a binding in the JSON." },
      { "id": "tools", "target": "toolsMenu", "do": "open:toolsMenu", "title": "Device addresses", "text": "Tools > Device addresses fills Addr_ values from the manufacturer's map or MIB, with the document and page, then a named person signs them off." },
      { "id": "native", "target": "native", "do": "close:toolsMenu;foot:native", "title": "The binding in JSON", "text": "Look for opcItemPath: it is a bindType parameter object, not plain text. Plain text reads Bad (proven in the sandbox)." }
    ]
  },
  {
    "id": "bench",
    "title": "The test bench",
    "page": "/test.html",
    "steps": [
      { "id": "gateway", "target": "svcGateway", "title": "The sandbox", "text": "The private Ignition gateway the checks run on, and how long its trial has left." },
      { "id": "sims", "target": "svcModbus", "title": "The simulators", "text": "Each simulator as the sandbox sees it: healthy or not, what it is serving, which UDT loaded it, and any fault that is on." },
      { "id": "totals", "target": "totals", "title": "Totals", "text": "How many UDTs pass each check so far." },
      { "id": "library", "target": "libraryCells", "title": "Whole library", "text": "Verify & build for every UDT at once, and the faceplates." },
      { "id": "grid", "target": "gridBody", "title": "Every UDT, every check", "text": "One row per UDT. n/a means the check does not apply, for example faults on a BACnet UDT. Filter above, then Run a row, a column, or everything shown." },
      { "id": "cell", "target": "drawer", "do": "cell:DataCenter/Electrical/UPS/UPS_Modbus|sim", "title": "One result in detail", "text": "Every point with its address, the expected value, the quality and the value read back, and the history underneath." }
    ]
  }
];
