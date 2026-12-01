"""Generate the FICTIONAL demo manuals used by the app's built-in document set.

Every company, product, value and procedure here is invented for this portfolio project.
They are written to look like typical installer documentation (specs, LED tables, commissioning,
troubleshooting) so the assistant can be demonstrated and measured without re-hosting anyone's
real manuals. Run:  python docs/demo/make_demo_docs.py   (needs `pip install reportlab`)
"""
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = Path(__file__).resolve().parent
ss = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=ss["Heading1"], fontSize=18, spaceAfter=10)
H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=13, spaceBefore=8, spaceAfter=6)
BODY = ParagraphStyle("b", parent=ss["BodyText"], fontSize=10, leading=14, spaceAfter=5)
WARN = ParagraphStyle("w", parent=BODY, backColor=colors.HexColor("#FFF4E5"), borderPadding=6,
                      borderColor=colors.HexColor("#F79009"), borderWidth=0.8, spaceBefore=6, spaceAfter=10)


def footer(name):
    def draw(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.grey)
        canvas.drawString(0.75 * inch, 0.5 * inch,
                          f"{name}  |  FICTIONAL DEMO DOCUMENT - invented company and equipment, not for real installations")
        canvas.drawRightString(7.75 * inch, 0.5 * inch, f"Page {doc.page}")
        canvas.restoreState()
    return draw


def table(rows, widths=None):
    t = Table(rows, colWidths=widths, hAlign="LEFT")
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
                           ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                           ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 9),
                           ("FONT", (0, 1), (-1, -1), "Helvetica", 9),
                           ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#98A2B3")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F4F7")])]))
    return t


def P(text, style=BODY):
    return Paragraph(text, style)


def build(filename, title, pages):
    """pages: list of lists of flowables (or tuples ('h2', text) / ('p', text) / ('warn', text) / ('t', rows, widths))."""
    story = []
    for i, page in enumerate(pages):
        for item in page:
            kind = item[0]
            if kind == "h1":
                story.append(P(item[1], H1))
            elif kind == "h2":
                story.append(P(item[1], H2))
            elif kind == "p":
                story.append(P(item[1]))
            elif kind == "warn":
                story.append(P("<b>WARNING:</b> " + item[1], WARN))
            elif kind == "t":
                story.append(table(item[1], item[2] if len(item) > 2 else None))
                story.append(Spacer(1, 8))
        if i < len(pages) - 1:
            story.append(PageBreak())
    doc = SimpleDocTemplate(str(OUT / filename), pagesize=letter, title=title, author="Demo content",
                            leftMargin=0.75 * inch, rightMargin=0.75 * inch, topMargin=0.75 * inch, bottomMargin=0.8 * inch)
    doc.build(story, onFirstPage=footer(title), onLaterPages=footer(title))


# ---------------------------------------------------------------- Helio HX-400 microinverter manual
HX400 = [
    [("h1", "Helio Systems HX-400 Microinverter"), ("p", "<b>Installation and Operation Manual</b>"),
     ("p", "Document HS-1040, Revision C"),
     ("p", "This manual covers installation, commissioning and troubleshooting of the HX-400 microinverter "
           "when used with the Helio HX Gateway. Read the whole manual before installing."),
     ("h2", "Contents"),
     ("t", [["Section", "Page"], ["Safety", "2"], ["Specifications", "3"], ["Mounting", "4"],
            ["AC wiring and branch circuits", "5"], ["Status LED", "6"], ["Commissioning", "7"],
            ["Troubleshooting: not reporting", "8"], ["Troubleshooting: low or no production", "9"],
            ["Event codes", "10"], ["Replacement (RMA) procedure", "11"]], [3.5 * inch, 1 * inch])],
    [("h2", "1. Safety"),
     ("p", "Only qualified, licensed installers may install or service the HX-400. Follow all local electrical codes."),
     ("warn", "Before servicing a microinverter, open the AC branch breaker and wait at least 5 minutes for internal "
              "capacitors to discharge."),
     ("warn", "Never disconnect the DC connectors while the microinverter is producing power. Cover the module or "
              "open the AC breaker first."),
     ("p", "The HX-400 is designed for rapid shutdown: when AC power is removed, DC output from the microinverter "
           "stops within 30 seconds. Do not bypass or defeat rapid shutdown."),
     ("p", "Do not open the microinverter enclosure. There are no user-serviceable parts inside, and opening it voids the warranty."),
     ("p", "Wear insulated gloves and eye protection when working on roof-mounted equipment.")],
    [("h2", "2. Specifications"),
     ("t", [["Parameter", "Value"], ["Recommended module power", "300 - 480 W (STC)"],
            ["Maximum DC input voltage", "60 V"], ["MPPT operating range", "22 - 48 V"],
            ["Maximum DC input current", "14 A"], ["Maximum continuous AC output", "380 VA"],
            ["Nominal AC voltage", "240 V split-phase (211 - 264 V range)"],
            ["Maximum units per 20 A branch circuit", "12 (240 V)"],
            ["Operating temperature", "-40 C to +65 C"], ["Enclosure rating", "NEMA 6 / IP67"],
            ["Communication", "Power-line communication (PLC) to HX Gateway"],
            ["Weight", "1.1 kg"], ["Warranty", "25 years"]], [3 * inch, 3 * inch])],
    [("h2", "3. Mounting"),
     ("p", "1. Attach the HX-400 to the racking rail under the module, with the label side facing away from the roof."),
     ("p", "2. Torque the mounting bolt to <b>9 N-m</b> (80 in-lb). Do not over-tighten."),
     ("p", "3. Leave at least <b>2 cm</b> clearance between the microinverter and the roof surface, and 1.5 cm between the "
           "microinverter and the back of the module, for cooling."),
     ("p", "4. Before installing the module, peel the serial number sticker from the microinverter and place it on the "
           "installation map for that position. You will need it during commissioning."),
     ("p", "5. Ground the racking according to the racking manufacturer's instructions. The HX-400 is double-insulated "
           "and does not need a separate grounding electrode conductor.")],
    [("h2", "4. AC wiring and branch circuits"),
     ("p", "Connect microinverters in a daisy chain with the HX AC trunk cable. Cap every unused trunk connector with an "
           "HX sealing cap; an uncapped connector can let water in and cause intermittent AC faults."),
     ("p", "Branch circuit limit: no more than <b>12 HX-400 units on a 20 A</b> two-pole breaker at 240 V."),
     ("p", "Terminate the end of each trunk with an HX terminator. Install a junction box where the trunk transitions to "
           "building wiring."),
     ("p", "For balanced phase loading, alternate the starting phase of each branch circuit where possible. The HX Gateway must "
           "be powered from a circuit on the same service so power-line communication can reach every branch."),
     ("p", "Voltage drop on the AC trunk should be kept below 2%. Use a larger conductor for the home run on long branches.")],
    [("h2", "5. Status LED"),
     ("p", "The LED is on the underside of the microinverter and is visible from the attic side or by looking under the "
           "module edge. It lights for 3 minutes after DC power is applied, and whenever the unit is producing."),
     ("t", [["LED", "Meaning", "Action"],
            ["Flashing green", "Producing power and communicating with the gateway", "None"],
            ["Flashing orange", "Producing power but NOT communicating with the gateway", "See page 8"],
            ["Solid orange", "Waiting for grid: AC voltage or frequency out of range", "Check AC breaker and grid voltage"],
            ["Solid red", "DC input fault (module voltage below 22 V or above 60 V)", "Check module connection and DC voltage"],
            ["Flashing red", "Ground fault detected (GFDI) - unit shut down", "See event code 0x31, page 10"],
            ["Off", "No DC power (night, or module disconnected)", "Check DC connectors"]],
      [1.2 * inch, 3.1 * inch, 2.2 * inch])],
    [("h2", "6. Commissioning"),
     ("p", "1. Install and power the HX Gateway first and connect it to the internet (see the HX Gateway Installation Guide)."),
     ("p", "2. Close the AC breakers for all microinverter branches."),
     ("p", "3. In the Helio Installer app, open the site, select <b>Array Builder</b>, and scan each serial label from your "
           "installation map into its position."),
     ("p", "4. On the gateway, start a device scan (Gateway menu > Devices > Scan). Microinverters normally report to the "
           "gateway within <b>30 minutes</b> of AC power-on."),
     ("p", "5. Confirm every microinverter LED is flashing green and that the app shows the expected unit count."),
     ("p", "6. Select <b>Finish commissioning</b> to apply the grid profile. The grid profile must match the utility's "
           "interconnection requirements; do not change it after the system is approved without utility consent.")],
    [("h2", "7. Troubleshooting: microinverter not reporting"),
     ("p", "Symptom: a unit is missing from the app, or its LED is flashing orange."),
     ("p", "1. Check the LED. Flashing orange means the unit is producing power but cannot talk to the gateway."),
     ("p", "2. Confirm the gateway shows <b>online</b> in the Installer app. If the gateway is offline, fix the gateway first."),
     ("p", "3. Confirm the serial number was scanned into Array Builder. Units that were never scanned are not shown."),
     ("p", "4. Run a new device scan from the gateway (Devices > Scan) and wait 30 minutes."),
     ("p", "5. If units are still missing after 2 hours, check that the gateway is plugged into an outlet on the same "
           "electrical service, not on a UPS, surge-protected power strip, or a separate sub-panel fed by a transformer. "
           "These block power-line communication."),
     ("p", "6. If a whole branch is missing, check that branch's breaker and the trunk terminator.")],
    [("h2", "8. Troubleshooting: low or no production"),
     ("p", "1. Compare the unit with its neighbors in the app. Shading, soiling or a different module orientation explains most "
           "single-unit differences."),
     ("p", "2. If the LED is solid red, measure the module's open-circuit voltage at the DC connectors (with the AC breaker "
           "open). It must be between 22 V and 60 V. A reading near 0 V usually means a damaged module cable."),
     ("p", "3. If the LED is solid orange, measure AC voltage at the junction box. The unit waits until voltage is between 211 V "
           "and 264 V and frequency is between 59.3 Hz and 60.5 Hz for 5 minutes."),
     ("p", "4. If production drops every afternoon on hot days, check clearances (page 4). The HX-400 reduces output "
           "(derates) above 65 C internal temperature."),
     ("p", "5. If one unit reports 0 W during the day with a flashing green LED, swap its DC connection with a neighboring "
           "module to tell a module fault from a microinverter fault.")],
    [("h2", "9. Event codes"),
     ("p", "Event codes appear in the Installer app under Devices > (serial) > Events."),
     ("t", [["Code", "Event", "Recommended action"],
            ["0x11", "AC voltage out of range", "Measure grid voltage; check for loose neutral"],
            ["0x12", "AC frequency out of range", "Usually a utility event; clears automatically"],
            ["0x21", "DC voltage too low", "Check module and DC connectors"],
            ["0x22", "DC voltage too high", "Module Voc exceeds 60 V; check module compatibility"],
            ["0x31", "Ground fault (GFDI)", "Inspect DC cables for damage; clear from the app after repair"],
            ["0x41", "Over-temperature derate", "Check clearances and airflow"],
            ["0x51", "Communication lost for 24 h", "Follow the not-reporting steps on page 8"],
            ["0x61", "Grid profile not set", "Finish commissioning in the Installer app"]],
      [0.7 * inch, 2.2 * inch, 3.6 * inch]),
     ("p", "A ground fault (0x31) latches: the unit stays off until the fault is repaired and cleared in the app.")],
    [("h2", "10. Replacement (RMA) procedure"),
     ("p", "1. Confirm the fault with the troubleshooting steps and note the event codes."),
     ("p", "2. Open a return request in the Helio Partner Portal with the serial number, the event codes, and photos of the LED."),
     ("p", "3. Open the AC breaker and wait 5 minutes. Cover the module or disconnect DC only when the unit is not producing."),
     ("p", "4. Remove the failed unit and install the replacement (torque 9 N-m)."),
     ("p", "5. In the Installer app, use <b>Replace device</b> to swap the old serial for the new one. Do not add the new "
           "unit as an extra device, or the site will show one unit missing forever."),
     ("p", "Labor reimbursement is not covered in this manual. Contact Helio partner support.")],
]

# ---------------------------------------------------------------- Helio HX Gateway guide
GATEWAY = [
    [("h1", "Helio Systems HX Gateway"), ("p", "<b>Installation Guide</b>"), ("p", "Document HS-2010, Revision B"),
     ("p", "The HX Gateway collects data from HX-400 microinverters over power-line communication, sends it to the "
           "Helio cloud, and measures production and consumption with optional current transformers (CTs)."),
     ("h2", "In the box"),
     ("t", [["Item", "Qty"], ["HX Gateway", "1"], ["Mounting bracket", "1"], ["Production CT (red label)", "1"],
            ["Consumption CTs (blue label)", "2"], ["Ethernet cable, 3 m", "1"]], [4 * inch, 1 * inch])],
    [("h2", "1. Mounting and power"),
     ("p", "Mount the gateway indoors or in a rain-tight enclosure, within 30 m (cable length) of the main service panel."),
     ("p", "Power the gateway from a dedicated 15 A or 20 A circuit on the same electrical service as the microinverters. "
           "Do not plug it into a UPS, a surge-protected power strip, or a GFCI outlet that also feeds other loads; these "
           "can filter out power-line communication."),
     ("warn", "Installing CTs requires working inside the service panel. De-energize the panel or follow your company's "
              "energized-work procedures.")],
    [("h2", "2. Network connection"),
     ("p", "Ethernet is recommended. Wi-Fi is supported on <b>2.4 GHz networks only</b>. 5 GHz networks are not supported "
           "and will not appear in the network list."),
     ("p", "The gateway needs outbound internet access on <b>TCP port 443</b> (HTTPS) and UDP port 123 (time sync). No inbound "
           "ports are required."),
     ("p", "Guest networks and networks with a captive portal (a login page) are not supported."),
     ("p", "A cellular modem (HX-CELL) can be used where the homeowner has no internet. Insert it in the USB port before "
           "powering on the gateway."),
     ("p", "To join Wi-Fi: press the AP button for 2 seconds, connect a phone to the network HX-GW-XXXX (last 4 of the serial), "
           "and finish setup in the Installer app.")],
    [("h2", "3. Status lights"),
     ("t", [["Light", "State", "Meaning"],
            ["Network", "Solid green", "Connected to the Helio cloud"],
            ["Network", "Flashing green", "Connecting (normal for up to 5 minutes after power-on)"],
            ["Network", "Amber", "Local network OK but no cloud connection. Check firewall port 443"],
            ["Network", "Off", "No network. Check the Ethernet cable or Wi-Fi password"],
            ["Devices", "Solid green", "All scanned microinverters reporting"],
            ["Devices", "Amber", "At least one microinverter not reporting"],
            ["Devices", "Flashing green", "Device scan in progress"],
            ["Power", "Solid green", "Powered on"],
            ["Power", "Red", "Hardware fault. Power cycle once; if it stays red, replace the gateway"]],
      [1.1 * inch, 1.4 * inch, 4 * inch])],
    [("h2", "4. Current transformers (CTs)"),
     ("p", "1. Clamp the <b>production CT</b> (red label) around one line conductor of the solar circuit, with the arrow pointing "
           "toward the load (away from the solar breaker, toward the grid)."),
     ("p", "2. Clamp one <b>consumption CT</b> (blue label) around each main service conductor (L1 and L2), arrows pointing "
           "toward the house loads."),
     ("p", "3. In the Installer app, enable metering and run the <b>CT check</b>. It reports power on each CT."),
     ("p", "Common CT problems: production shows negative power at midday means the production CT is reversed. "
           "Consumption that is far too low (or negative) usually means a consumption CT is on the wrong conductor or reversed. "
           "Reverse the CT or use Settings > Metering > Invert CT in the app.")],
    [("h2", "5. Firmware and troubleshooting"),
     ("p", "The gateway updates its own firmware and the microinverters' firmware automatically overnight. Updates can take "
           "up to 4 hours; microinverters may briefly stop reporting during an update. Do not unplug the gateway during an update."),
     ("p", "<b>Gateway shows offline in the app:</b> check the Network light. Amber means a firewall or DNS problem: ask the "
           "homeowner's IT contact to allow outbound TCP 443. Off means no network connection."),
     ("p", "<b>Wi-Fi keeps dropping:</b> check signal strength in the app (it should be better than -70 dBm). Use Ethernet or a "
           "powerline Ethernet adapter on the same circuit if Wi-Fi is weak."),
     ("p", "<b>Factory reset:</b> hold the Reset button for 15 seconds until all lights flash. This erases network settings but "
           "keeps the microinverter array map stored in the cloud."),
     ("p", "If the Power light stays red after one power cycle, open a replacement request in the Helio Partner Portal.")],
]

# ---------------------------------------------------------------- Northline StringMax inverter
STRINGMAX = [
    [("h1", "Northline Power StringMax 7.6 Inverter"), ("p", "<b>Installation Manual</b>"), ("p", "Document NP-SM76-IM, Version 2.1"),
     ("p", "The StringMax 7.6 is a single-phase, transformerless string inverter with two MPPT inputs, an integrated DC "
           "disconnect, and arc-fault protection. It works with Northline SafeLink module-level rapid shutdown devices.")],
    [("h2", "1. Safety"),
     ("warn", "PV modules produce DC voltage whenever they are in light. Opening the DC disconnect does not de-energize the "
              "conductors between the modules and the inverter."),
     ("p", "After turning off AC and DC, wait <b>10 minutes</b> before opening the wiring compartment."),
     ("p", "The inverter must be installed by a qualified person according to local codes."),
     ("p", "Rapid shutdown: pressing the rapid shutdown initiator (or turning off AC) commands SafeLink devices to reduce "
           "array conductors to a safe voltage within 30 seconds. Never bypass rapid shutdown devices.")],
    [("h2", "2. Specifications"),
     ("t", [["Parameter", "Value"], ["Rated AC power", "7,600 W"], ["Nominal AC voltage", "240 V"],
            ["Maximum continuous output current", "32 A"], ["Recommended AC breaker", "40 A"],
            ["Maximum DC input voltage", "600 V"], ["MPPT voltage range", "200 - 480 V"],
            ["Start-up voltage", "150 V"], ["Number of MPPT inputs", "2"],
            ["Maximum input current per MPPT", "15 A"], ["Maximum efficiency", "98.1%"],
            ["Operating temperature", "-25 C to +60 C (derates above 45 C)"], ["Enclosure", "NEMA 4X"],
            ["Weight", "21 kg"]], [3 * inch, 3 * inch])],
    [("h2", "3. Mounting"),
     ("p", "Mount vertically on a wall that can support at least 4 times the inverter weight. Do not mount in direct midday "
           "sun if possible; heat causes derating above 45 C."),
     ("t", [["Clearance", "Minimum"], ["Above", "30 cm"], ["Below", "30 cm"], ["Sides", "15 cm"],
            ["Front (service access)", "90 cm"]], [3 * inch, 2 * inch]),
     ("p", "When installing more than one inverter, do not mount one directly above another.")],
    [("h2", "4. DC wiring"),
     ("p", "1. Confirm the string open-circuit voltage at the coldest expected temperature stays below 600 V."),
     ("p", "2. Check polarity of every string with a meter before connecting. Reverse polarity can damage the inverter and "
           "is not covered by the warranty."),
     ("p", "3. Strings connected to the same MPPT must have the same number of modules, orientation, and tilt."),
     ("p", "4. Turn the DC disconnect to OFF before inserting the connectors. Torque the DC terminal screws to 1.2 N-m if using "
           "the terminal block instead of connectors.")],
    [("h2", "5. AC wiring and grid settings"),
     ("p", "Connect L1, L2 and ground to the AC terminal block (torque 2.5 N-m). A neutral connection is required for voltage "
           "sensing in some regions; check the country/grid setting."),
     ("p", "Use a 40 A two-pole breaker and conductors sized for 32 A continuous current."),
     ("p", "During commissioning, choose the grid code that the utility approved. The inverter will not produce until a grid code "
           "is selected (display shows <b>E-021 Grid code not set</b>).")],
    [("h2", "6. Commissioning"),
     ("p", "1. Turn on the AC breaker. The display shows the firmware version and asks for the grid code."),
     ("p", "2. Select the grid code and confirm."),
     ("p", "3. Turn the DC disconnect to ON. The inverter checks isolation resistance and then waits 5 minutes (grid "
           "connection countdown)."),
     ("p", "4. Connect to the inverter's Wi-Fi hotspot NP-SM-XXXX with the Northline Setup app and add it to the monitoring site."),
     ("p", "5. Verify that production starts and that each MPPT shows similar voltage for similar strings.")],
    [("h2", "7. Error codes"),
     ("t", [["Code", "Description", "Action"],
            ["E-011", "Grid voltage high", "Measure AC voltage; ask the utility if it is consistently above 264 V"],
            ["E-012", "Grid voltage low", "Check AC breaker and wiring torque"],
            ["E-021", "Grid code not set", "Select the grid code on the display"],
            ["E-031", "Isolation fault (low insulation resistance)", "Test each string's insulation; look for damaged cables or wet connectors"],
            ["E-041", "Arc fault detected", "See arc fault procedure below"],
            ["E-051", "Over-temperature", "Check clearances and shading of the inverter"],
            ["E-061", "SafeLink communication lost", "Check rapid shutdown initiator is ON; check SafeLink devices"],
            ["E-071", "String reverse polarity", "Turn DC OFF immediately and correct the wiring"]],
      [0.7 * inch, 2.4 * inch, 3.4 * inch]),
     ("p", "<b>Arc fault (E-041) procedure:</b> the inverter stops and stays off. Turn DC OFF, inspect all DC connectors and "
           "cable runs for loose, burned or mismatched connectors (mixing connector brands is a common cause), repair, then hold "
           "the display's OK button for 5 seconds to clear the fault. Repeated arc faults on the same string require a "
           "full inspection of that string.")],
]

# ---------------------------------------------------------------- Northline PowerVault battery datasheet
POWERVAULT = [
    [("h1", "Northline Power PowerVault 10"), ("p", "<b>Battery Datasheet and Quick Reference</b>"), ("p", "Document NP-PV10-DS, Rev 1"),
     ("t", [["Parameter", "Value"], ["Usable energy", "10.0 kWh"], ["Chemistry", "Lithium iron phosphate (LFP)"],
            ["Continuous power", "5.0 kW"], ["Peak power (10 s)", "7.5 kW"], ["Round-trip efficiency", "90%"],
            ["Nominal voltage", "51.2 V DC"], ["Maximum units stacked", "3 (30 kWh)"],
            ["Operating temperature (charge)", "0 C to 45 C"], ["Operating temperature (discharge)", "-10 C to 50 C"],
            ["Enclosure", "IP55, indoor or outdoor"], ["Weight", "105 kg"], ["Warranty", "10 years or 6,000 cycles"]],
      [3 * inch, 3 * inch])],
    [("h2", "Installation notes"),
     ("p", "Mount on a level floor or wall bracket rated for the weight. Keep 15 cm clearance on each side and 30 cm above."),
     ("p", "Do not install in a bedroom or other sleeping area, or where the temperature can fall below 0 C during charging; the battery "
           "will not charge below 0 C."),
     ("p", "The PowerVault 10 is AC-coupled through the Northline Hybrid Interface and works with the StringMax 7.6. "
           "Backup requires the Northline Backup Switch."),
     ("h2", "Battery status light"),
     ("t", [["Light", "Meaning"], ["Solid blue", "Idle, healthy"], ["Breathing blue", "Charging or discharging"],
            ["Solid yellow", "Temperature out of range: charging paused"], ["Flashing red", "Battery fault: contact Northline support"],
            ["Off", "Battery switched off or in storage mode"]], [2 * inch, 4.5 * inch]),
     ("p", "To wake a battery from storage mode, press the power button for 3 seconds.")],
]


if __name__ == "__main__":
    build("Helio_HX400_Microinverter_Manual.pdf", "Helio HX-400 Microinverter Manual", HX400)
    build("Helio_HX_Gateway_Install_Guide.pdf", "Helio HX Gateway Install Guide", GATEWAY)
    build("Northline_StringMax_7.6_Install_Manual.pdf", "Northline StringMax 7.6 Install Manual", STRINGMAX)
    build("Northline_PowerVault_10_Datasheet.pdf", "Northline PowerVault 10 Datasheet", POWERVAULT)
    print("Wrote 4 demo PDFs to", OUT)
