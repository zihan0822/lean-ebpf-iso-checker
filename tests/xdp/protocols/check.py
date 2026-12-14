"""Expected packet traces and summaries for the compiled protocol fixtures."""


def protocol_checks():
    # Build inputs in wire order. The high nibble of the VLAN tag tests the ID mask.
    checks = [
        "def frame (fields : List UInt8) : State := "
        "{ witness with packet := List.replicate 12 0 ++ fields }",
        "def vlanFrame (id : UInt8) := frame [0x81, 0, 0xb0, id, 8, 0]",
        "def ipFrame (header proto : UInt8) := frame "
        "([8, 0, header] ++ List.replicate 8 0 ++ [proto] ++ List.replicate 12 0 ++ [0, 53])",
        "def truncateFrame (s : State) (n : Nat) := { s with packet := s.packet.take n }",
        "def etherRead := bytes .read 12 2",
        "def tagRead := etherRead ++ bytes .read 14 2",
        "def headerRead := etherRead ++ bytes .read 14 1",
        "def protocolRead := headerRead ++ bytes .read 23 1",
        "example : summarize {} inspectVlan = expectedReads [12,13,14,15,16,17] := by decide +kernel",
        "example : summarize {} rewriteVlan = some (packetRegions .read (some 12) 2 ++ "
        "packetRegions .write (some 14) 2) := by decide +kernel",
        "example : summarize {} inspectIPv4 = expectedReads [12,13,14,23,36,37] := by decide +kernel",
    ]
    cases = {
        "inspectVlan": [
            ("ipFrame 0x45 17", "etherRead"),
            ("truncateFrame (vlanFrame 100) 15", "etherRead"),
            ("truncateFrame (vlanFrame 100) 17", "tagRead"),
            ("vlanFrame 101", "tagRead"),
            ("vlanFrame 100", "tagRead ++ bytes .read 16 2"),
        ],
        "rewriteVlan": [
            ("ipFrame 0x45 17", "etherRead"),
            ("truncateFrame (vlanFrame 100) 15", "etherRead"),
            ("truncateFrame (vlanFrame 100) 16", "etherRead ++ bytes .write 14 2"),
        ],
        "inspectIPv4": [
            ("vlanFrame 100", "etherRead"),
            ("truncateFrame (ipFrame 0x45 17) 14", "etherRead"),
            ("ipFrame 0x46 17", "headerRead"),
            ("truncateFrame (ipFrame 0x45 17) 23", "headerRead"),
            ("ipFrame 0x45 6", "protocolRead"),
            ("truncateFrame (ipFrame 0x45 17) 37", "protocolRead"),
            ("ipFrame 0x45 17", "protocolRead ++ bytes .read 36 2"),
        ],
    }
    for name, traces in cases.items():
        for state, events in [("truncateFrame witness 13", "[]"), *traces]:
            checks.append(f"example : trace ({state}) {name} = {events} := by decide +kernel")
    return checks
