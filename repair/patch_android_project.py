#!/usr/bin/env python3
"""Apply BLE identity fixes and Piconet product/UI changes to the unpacked Android project."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
path = root / "app/src/main/java/org/lweb/launcher/LwebBleController.java"
source = path.read_text(encoding="utf-8")

def replace_once(old: str, new: str, label: str) -> None:
    global source
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one match, found {count}")
    source = source.replace(old, new, 1)

replace_once(
    "import java.util.UUID;\n",
    "import java.util.UUID;\nimport java.util.HashSet;\nimport java.util.Set;\n",
    "imports",
)
replace_once(
    "    private Listener listener;\n",
    "    private Listener listener;\n"
    "    private String expectedTargetNodeId;\n"
    "    private boolean expectedTargetMatched = true;\n"
    "    private final Set<String> rejectedTargetScanAddresses = new HashSet<>();\n",
    "target state",
)

start_marker = '    @SuppressLint("MissingPermission")\n    public void scanAndConnect(final String targetNodeId) {'
end_marker = '    @SuppressLint("MissingPermission")\n    public void scanNearby'
start = source.find(start_marker)
end = source.find(end_marker, start + len(start_marker)) if start >= 0 else -1
if start < 0 or end < 0:
    raise SystemExit("scanAndConnect method boundaries were not found")
replacement = """    @SuppressLint("MissingPermission")
    public void scanAndConnect(final String targetNodeId) {
        if (adapter == null || !adapter.isEnabled()) { status("BLE state: Bluetooth is unavailable or disabled"); return; }
        if (Build.VERSION.SDK_INT >= 31 && context.checkSelfPermission("android.permission.BLUETOOTH_SCAN") != 0) { status("BLE state: scan permission is required"); return; }
        scanner = adapter.getBluetoothLeScanner();
        if (scanner == null) { status("BLE state: scanner is unavailable"); return; }
        expectedTargetNodeId = targetNodeId;
        expectedTargetMatched = targetNodeId == null;
        rejectedTargetScanAddresses.clear();
        startTargetScan();
    }

    @SuppressLint("MissingPermission")
    private void startTargetScan() {
        if (scanner == null) scanner = adapter.getBluetoothLeScanner();
        if (scanner == null) { status("BLE state: scanner is unavailable"); return; }
        ScanFilter filter = new ScanFilter.Builder().setServiceUuid(new ParcelUuid(SERVICE_UUID)).build();
        ScanSettings settings = new ScanSettings.Builder().setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).setPhy(ScanSettings.PHY_LE_ALL_SUPPORTED).build();
        status(expectedTargetNodeId == null ? "BLE state: scanning for any Lweb node" : "BLE state: scanning for requested Lweb node " + expectedTargetNodeId);
        activeScanCallback = new ScanCallback() {
            @Override public void onScanResult(int callbackType, ScanResult result) {
                String address = result.getDevice().getAddress();
                if (expectedTargetNodeId != null && rejectedTargetScanAddresses.contains(address)) return;
                scanner.stopScan(activeScanCallback);
                status("BLE state: candidate " + address + "; verifying Lweb node identity after GATT connection");
                connect(result.getDevice());
            }
            @Override public void onScanFailed(int errorCode) { status("BLE state: scan failed: " + errorCode); }
        };
        scanner.startScan(java.util.Collections.singletonList(filter), settings, activeScanCallback);
    }

"""
source = source[:start] + replacement + source[end:]

replace_once(
    "    public void scanNearby(DeviceListener deviceListener) {\n",
    "    public void scanNearby(DeviceListener deviceListener) {\n"
    "        expectedTargetNodeId = null;\n"
    "        expectedTargetMatched = true;\n"
    "        rejectedTargetScanAddresses.clear();\n",
    "nearby scan reset",
)
replace_once(
    "    public void connectDevice(BluetoothDevice device) { connect(device); }\n",
    "    public void connectDevice(BluetoothDevice device) {\n"
    "        expectedTargetNodeId = null;\n"
    "        expectedTargetMatched = true;\n"
    "        rejectedTargetScanAddresses.clear();\n"
    "        connect(device);\n"
    "    }\n",
    "manual connect reset",
)
replace_once(
    '                } else if (newState == BluetoothProfile.STATE_DISCONNECTED) status("GATT state: disconnected (code " + statusCode + ")");\n',
    '                } else if (newState == BluetoothProfile.STATE_DISCONNECTED) {\n'
    '                    status("GATT state: disconnected (code " + statusCode + ")");\n'
    '                    if (expectedTargetNodeId != null && !expectedTargetMatched) {\n'
    '                        rejectedTargetScanAddresses.add(g.getDevice().getAddress());\n'
    '                        if (gatt == g) gatt = null;\n'
    '                        g.close();\n'
    '                        status("BLE state: candidate was not the requested node; resuming scan");\n'
    '                        startTargetScan();\n'
    '                    }\n'
    '                }\n',
    "resume scan after rejected peer",
)
replace_once(
    "    private void receiveCentral(BluetoothGatt g, BluetoothGattCharacteristic characteristic, byte[] value) {\n",
    "    private static String nodeIdText(byte[] bytes) {\n"
    '        final String alphabet = "abcdefghijklmnopqrstuvwxyz234567";\n'
    "        StringBuilder out = new StringBuilder();\n"
    "        int buffer = 0;\n"
    "        int bits = 0;\n"
    "        for (byte value : bytes) {\n"
    "            buffer = (buffer << 8) | (value & 255);\n"
    "            bits += 8;\n"
    "            while (bits >= 5) {\n"
    "                bits -= 5;\n"
    "                out.append(alphabet.charAt((buffer >> bits) & 31));\n"
    "            }\n"
    "        }\n"
    "        if (bits > 0) out.append(alphabet.charAt((buffer << (5 - bits)) & 31));\n"
    "        return out.toString();\n"
    "    }\n\n"
    '    @SuppressLint("MissingPermission")\n'
    "    private void receiveCentral(BluetoothGatt g, BluetoothGattCharacteristic characteristic, byte[] value) {\n",
    "receive identity encoder and permission annotation",
)
replace_once(
    '            if (type == LwebHandshake.HELLO) {\n'
    '                status("Lweb handshake: peer HELLO verified; sending CHALLENGE");\n'
    '                write(g, characteristic, handshake.challenge(LwebHandshake.nodeIdFromMessage(value), "/status"));\n',
    '            if (type == LwebHandshake.HELLO) {\n'
    '                byte[] peerNodeIdBytes = LwebHandshake.nodeIdFromMessage(value);\n'
    '                String peerNodeId = nodeIdText(peerNodeIdBytes);\n'
    '                if (expectedTargetNodeId != null && !expectedTargetNodeId.equals(peerNodeId)) {\n'
    '                    rejectedTargetScanAddresses.add(g.getDevice().getAddress());\n'
    '                    status("Lweb identity mismatch: expected " + expectedTargetNodeId + " but found " + peerNodeId);\n'
    '                    g.disconnect();\n'
    '                    return;\n'
    '                }\n'
    '                expectedTargetMatched = true;\n'
    '                status("Lweb handshake: requested peer identity matched; sending CHALLENGE");\n'
    '                write(g, characteristic, handshake.challenge(peerNodeIdBytes, "/status"));\n',
    "verify requested node identity",
)

path.write_text(source, encoding="utf-8")
print(f"Patched {path}")


# Piconet product identity, local peer names, and compact navigation.
main_path = root / "app/src/main/java/org/lweb/launcher/MainActivity.java"
main = main_path.read_text(encoding="utf-8")

def main_replace(old: str, new: str, label: str) -> None:
    global main
    count = main.count(old)
    if count != 1:
        raise SystemExit(f"UI {label}: expected exactly one match, found {count}")
    main = main.replace(old, new, 1)

main_replace(
    "import java.util.HashMap;\nimport java.util.Map;\n",
    "import java.util.HashMap;\nimport java.util.Map;\n",
    "collection imports",
)
main_replace(
    "    private final Map<String, TextView> deviceRows = new HashMap<>();\n    private BluetoothDevice selectedBleDevice;\n",
    "    private final Map<String, LinearLayout> deviceRows = new HashMap<>();\n"
    "    private BluetoothDevice selectedBleDevice;\n"
    "    private PeerNameStore peerNameStore;\n",
    "peer row state",
)
main_replace(
    "        super.onCreate(state);\n        buildUi();",
    "        super.onCreate(state);\n        peerNameStore = new PeerNameStore(this);\n        buildUi();",
    "peer name initialization",
)
main_replace('label("LWEB", 24, ACCENT)', 'label("PICONET", 24, ACCENT)', "brand title")
main_replace('label("LOCAL RADIO", 11, MUTED)', 'label("LOCAL MESH", 11, MUTED)', "brand subtitle")
main_replace('label("READY  ·  choose Scan or Connection", 12, ACCENT)', 'label("READY  ·  your nearby network", 12, ACCENT)', "ready status")
old_tabs = """        LinearLayout tabs = new LinearLayout(this); tabs.setOrientation(LinearLayout.VERTICAL); tabs.setPadding(10, 8, 10, 10); tabs.setBackgroundColor(Color.rgb(18, 29, 33));
        LinearLayout first = new LinearLayout(this); first.setOrientation(LinearLayout.HORIZONTAL);
        first.addView(tab("PEERS", v -> showPage(peersPage)), new LinearLayout.LayoutParams(0, 58, 1));
        first.addView(tab("SCAN", v -> showPage(scanPage)), new LinearLayout.LayoutParams(0, 58, 1));
        first.addView(tab("SESSION", v -> showPage(connectionPage)), new LinearLayout.LayoutParams(0, 58, 1));
        LinearLayout second = new LinearLayout(this); second.setOrientation(LinearLayout.HORIZONTAL);
        second.addView(tab("MANAGER", v -> showPage(managerPage)), new LinearLayout.LayoutParams(0, 58, 1));
        second.addView(tab("SETTINGS", v -> showPage(settingsPage)), new LinearLayout.LayoutParams(0, 58, 1));
        tabs.addView(first); tabs.addView(second);
        return tabs;"""
new_tabs = """        LinearLayout tabs = new LinearLayout(this); tabs.setOrientation(LinearLayout.HORIZONTAL); tabs.setPadding(6, 8, 6, 10); tabs.setBackgroundColor(Color.rgb(18, 29, 33));
        tabs.addView(tab("PEERS", v -> showPage(peersPage)), new LinearLayout.LayoutParams(0, 54, 1));
        tabs.addView(tab("SCAN", v -> showPage(scanPage)), new LinearLayout.LayoutParams(0, 54, 1));
        tabs.addView(tab("SESSION", v -> showPage(connectionPage)), new LinearLayout.LayoutParams(0, 54, 1));
        tabs.addView(tab("MORE", v -> showPage(managerPage)), new LinearLayout.LayoutParams(0, 54, 1));
        return tabs;"""
main_replace(old_tabs, new_tabs, "bottom navigation")
main_replace('button("OPEN RADIO MANAGER", ACCENT)', 'button("OPEN PICONET MANAGER", ACCENT)', "manager label")
main_replace(
    '        Button scanner = button("OPEN BLE SCANNER", ACCENT); scanner.setOnClickListener(v -> showPage(scanPage)); page.addView(scanner, buttonParams());\n        return scrollPage(page);',
    '        Button scanner = button("OPEN BLE SCANNER", ACCENT); scanner.setOnClickListener(v -> showPage(scanPage)); page.addView(scanner, buttonParams());\n'
    '        Button settings = button("SETTINGS & DIAGNOSTICS", MUTED); settings.setOnClickListener(v -> showPage(settingsPage)); page.addView(settings, buttonParams());\n'
    '        return scrollPage(page);',
    "manager settings entry",
)
old_device = """        BluetoothDevice device = result.getDevice(); String address = device.getAddress(); TextView row = deviceRows.get(address);
        if (row == null) { row = label("", 13, TEXT); row.setPadding(16, 14, 16, 14); row.setBackground(card(PANEL)); final BluetoothDevice selected = device; row.setOnClickListener(v -> { if (ble != null) ble.stopNearbyScan(); selectedBleDevice = selected; showPage(connectionPage); append("Selected BLE peer " + address + ". Press CONNECT SELECTED GATT PEER."); }); deviceRows.put(address, row); deviceList.addView(row, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)); }
        String name = device.getName(); String phy = result.getPrimaryPhy() == BluetoothDevice.PHY_LE_CODED ? "CODED" : result.getPrimaryPhy() == BluetoothDevice.PHY_LE_2M ? "2M" : "1M"; int bytes = result.getScanRecord() == null || result.getScanRecord().getBytes() == null ? 0 : result.getScanRecord().getBytes().length;
        row.setText((name == null || name.isEmpty() ? "Unnamed BLE device" : name) + "\\n" + address + "\\nRSSI " + result.getRssi() + " dBm    PHY " + phy + "    ADV " + bytes + " bytes\\nTAP TO SELECT, THEN CONNECT IN SESSION");"""
new_device = """        BluetoothDevice device = result.getDevice(); String address = device.getAddress();
        LinearLayout row = deviceRows.get(address);
        if (row == null) {
            row = new LinearLayout(this); row.setOrientation(LinearLayout.VERTICAL); row.setPadding(16, 12, 16, 12); row.setBackground(card(PANEL));
            final BluetoothDevice selected = device;
            row.setOnClickListener(v -> { if (ble != null) ble.stopNearbyScan(); selectedBleDevice = selected; showPage(connectionPage); append("Selected " + peerNameStore.getName(address, safeDeviceName(selected)) + " (" + address + "). Press CONNECT SELECTED GATT PEER."); });
            row.setOnLongClickListener(v -> { editPeerName(selected); return true; });
            deviceRows.put(address, row);
            deviceList.addView(row, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        }
        String advertisedName = safeDeviceName(device);
        String friendlyName = peerNameStore.getName(address, advertisedName);
        String phy = result.getPrimaryPhy() == BluetoothDevice.PHY_LE_CODED ? "CODED" : result.getPrimaryPhy() == BluetoothDevice.PHY_LE_2M ? "2M" : "1M";
        int bytes = result.getScanRecord() == null || result.getScanRecord().getBytes() == null ? 0 : result.getScanRecord().getBytes().length;
        row.removeAllViews();
        TextView title = label(friendlyName, 17, TEXT); title.setTypeface(Typeface.DEFAULT_BOLD); row.addView(title);
        if (!friendlyName.equals(advertisedName)) row.addView(label("Broadcast name: " + advertisedName, 11, MUTED));
        TextView details = label(address + "\\nRSSI " + result.getRssi() + " dBm    PHY " + phy + "    ADV " + bytes + " bytes", 11, MUTED); details.setTypeface(Typeface.MONOSPACE); details.setPadding(0, 4, 0, 8); row.addView(details);
        Button rename = button("EDIT NAME", ACCENT); rename.setTextSize(11); rename.setOnClickListener(v -> editPeerName(device)); row.addView(rename, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 42));"""
main_replace(old_device, new_device, "device row with editable name")
main_replace(
    "    private void startWifi(boolean advertise) {",
    """    @SuppressLint("MissingPermission") private String safeDeviceName(BluetoothDevice device) {
        try { String name = device.getName(); return name == null || name.trim().isEmpty() ? "Nearby device" : name.trim(); }
        catch (SecurityException ignored) { return "Nearby device"; }
    }

    private void editPeerName(BluetoothDevice device) {
        String address;
        try { address = device.getAddress(); }
        catch (SecurityException error) { append("Bluetooth permission is required to edit this peer name."); return; }
        EditText name = new EditText(this); name.setSingleLine(true); name.setTextColor(TEXT); name.setHintTextColor(MUTED);
        name.setHint("Friendly name (blank restores broadcast name)");
        String alias = peerNameStore.getAlias(address); if (alias != null) name.setText(alias);
        new AlertDialog.Builder(this).setTitle("Name this device").setMessage("This label is saved only on this phone. It does not change the other device’s Bluetooth name or identity.")
                .setView(name).setPositiveButton("SAVE", (dialog, which) -> {
                    try { peerNameStore.setName(address, name.getText().toString()); refreshVisiblePeer(device); append("Saved local name for " + address + "."); }
                    catch (IllegalArgumentException error) { append("Name not saved: " + error.getMessage()); }
                }).setNeutralButton("RESET", (dialog, which) -> { peerNameStore.setName(address, ""); refreshVisiblePeer(device); append("Restored broadcast name for " + address + "."); })
                .setNegativeButton("CANCEL", null).show();
    }

    @SuppressLint("MissingPermission") private void refreshVisiblePeer(BluetoothDevice device) {
        LinearLayout row = deviceRows.get(device.getAddress());
        if (row == null) return;
        String name = peerNameStore.getName(device.getAddress(), safeDeviceName(device));
        row.removeAllViews();
        TextView title = label(name, 17, TEXT); title.setTypeface(Typeface.DEFAULT_BOLD); row.addView(title);
        TextView details = label(device.getAddress() + "\\nTap to select · long-press or EDIT NAME to rename", 11, MUTED); details.setTypeface(Typeface.MONOSPACE); row.addView(details);
        Button rename = button("EDIT NAME", ACCENT); rename.setOnClickListener(v -> editPeerName(device)); row.addView(rename, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 42));
    }

    private void startWifi(boolean advertise) {""",
    "peer rename dialogs",
)
main_path.write_text(main, encoding="utf-8")

peer_store = root / "app/src/main/java/org/lweb/launcher/PeerNameStore.java"
peer_store.write_text("""package org.lweb.launcher;

import android.content.Context;
import android.content.SharedPreferences;
import java.util.Locale;

/** Stores local-only, human-readable labels for remote Bluetooth peers. */
public final class PeerNameStore {
    interface Backend {
        String get(String key);
        void put(String key, String value);
        void remove(String key);
    }

    private static final String PREFS = "piconet_peer_names";
    private static final String PREFIX = "peer_";
    private static final int MAX_NAME_LENGTH = 40;
    private final Backend backend;

    public PeerNameStore(Context context) {
        SharedPreferences preferences = context.getApplicationContext()
                .getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        this.backend = new Backend() {
            @Override public String get(String key) { return preferences.getString(key, null); }
            @Override public void put(String key, String value) { preferences.edit().putString(key, value).apply(); }
            @Override public void remove(String key) { preferences.edit().remove(key).apply(); }
        };
    }

    PeerNameStore(Backend backend) {
        if (backend == null) throw new IllegalArgumentException("backend must not be null");
        this.backend = backend;
    }

    public String getName(String bluetoothAddress, String advertisedName) {
        return displayName(backend.get(keyFor(bluetoothAddress)), advertisedName);
    }

    /** Empty alias removes the local override and restores the advertised/default name. */
    public void setName(String bluetoothAddress, String alias) {
        String key = keyFor(bluetoothAddress);
        String normalized = normalize(alias);
        if (normalized.isEmpty()) backend.remove(key);
        else backend.put(key, normalized);
    }

    public String getAlias(String bluetoothAddress) {
        return backend.get(keyFor(bluetoothAddress));
    }

    static String displayName(String alias, String advertisedName) {
        if (alias != null) return alias;
        if (advertisedName != null && !advertisedName.trim().isEmpty()) return advertisedName.trim();
        return "Nearby device";
    }

    static String normalize(String value) {
        if (value == null) return "";
        String normalized = value.trim();
        if (normalized.length() > MAX_NAME_LENGTH) throw new IllegalArgumentException("Name must be 40 characters or fewer");
        for (int i = 0; i < normalized.length(); i++) {
            if (Character.isISOControl(normalized.charAt(i)))
                throw new IllegalArgumentException("Name cannot contain control characters");
        }
        return normalized;
    }

    static String keyFor(String address) {
        if (address == null || !address.matches("(?i)[0-9a-f]{2}(:[0-9a-f]{2}){5}"))
            throw new IllegalArgumentException("A valid Bluetooth address is required");
        return PREFIX + address.toUpperCase(Locale.ROOT).replace(':', '_');
    }
}
""", encoding="utf-8")

test_path = root / "app/src/test/java/org/lweb/launcher/PeerNameStoreTest.java"
test_path.write_text("""package org.lweb.launcher;

import org.junit.Test;
import java.util.HashMap;
import java.util.Map;
import static org.junit.Assert.*;

public class PeerNameStoreTest {
    private static final String ADDRESS = "a1:b2:c3:d4:e5:f6";

    private static final class MemoryBackend implements PeerNameStore.Backend {
        final Map<String, String> values = new HashMap<>();
        @Override public String get(String key) { return values.get(key); }
        @Override public void put(String key, String value) { values.put(key, value); }
        @Override public void remove(String key) { values.remove(key); }
    }

    @Test public void savesAndRestoresFriendlyNameAcrossStoreInstances() {
        MemoryBackend backend = new MemoryBackend();
        PeerNameStore first = new PeerNameStore(backend);
        first.setName(ADDRESS, "  Workshop phone  ");
        PeerNameStore reopened = new PeerNameStore(backend);
        assertEquals("Workshop phone", reopened.getName(ADDRESS, "BLE-7F3A"));
        assertEquals("Workshop phone", reopened.getAlias(ADDRESS));
    }

    @Test public void blankAliasRestoresBroadcastName() {
        MemoryBackend backend = new MemoryBackend();
        PeerNameStore store = new PeerNameStore(backend);
        store.setName(ADDRESS, "Desk sensor");
        store.setName(ADDRESS, "   ");
        assertNull(store.getAlias(ADDRESS));
        assertEquals("Sensor-X", store.getName(ADDRESS, " Sensor-X "));
    }

    @Test public void missingBroadcastNameHasReadableFallback() {
        assertEquals("Nearby device", PeerNameStore.displayName(null, null));
        assertEquals("Nearby device", PeerNameStore.displayName(null, "  "));
    }

    @Test public void bluetoothAddressKeyIsCaseInsensitive() {
        assertEquals(PeerNameStore.keyFor(ADDRESS), PeerNameStore.keyFor("A1:B2:C3:D4:E5:F6"));
    }

    @Test public void rejectsMalformedBluetoothAddresses() {
        try { PeerNameStore.keyFor("not-an-address"); fail("expected invalid address rejection"); }
        catch (IllegalArgumentException expected) { assertTrue(expected.getMessage().contains("Bluetooth address")); }
    }

    @Test public void acceptsFortyCharacterName() {
        assertEquals(40, PeerNameStore.normalize("1234567890123456789012345678901234567890").length());
    }

    @Test public void rejectsOverlongAlias() {
        try { PeerNameStore.normalize("12345678901234567890123456789012345678901"); fail("expected length rejection"); }
        catch (IllegalArgumentException expected) { assertTrue(expected.getMessage().contains("40")); }
    }

    @Test public void rejectsControlCharacters() {
        try { PeerNameStore.normalize("phone\\nname"); fail("expected control-character rejection"); }
        catch (IllegalArgumentException expected) { assertTrue(expected.getMessage().contains("control")); }
    }
}
""", encoding="utf-8")

strings = root / "app/src/main/res/values/strings.xml"
text = strings.read_text(encoding="utf-8")
if text.count("Lweb Launcher") != 1:
    raise SystemExit("app label string not found exactly once")
strings.write_text(text.replace("Lweb Launcher", "Piconet"), encoding="utf-8")

manifest = root / "app/src/main/AndroidManifest.xml"
text = manifest.read_text(encoding="utf-8")
if text.count('android:label="Lweb Launcher"') != 1:
    raise SystemExit("manifest app label not found exactly once")
manifest.write_text(text.replace('android:label="Lweb Launcher"', 'android:label="Piconet"'), encoding="utf-8")

settings = root / "settings.gradle"
text = settings.read_text(encoding="utf-8")
if text.count("rootProject.name = 'LwebLauncher'") != 1:
    raise SystemExit("Gradle project name not found exactly once")
settings.write_text(text.replace("rootProject.name = 'LwebLauncher'", "rootProject.name = 'Piconet'"), encoding="utf-8")

print("Applied Piconet branding, compact navigation, persistent local peer names, and peer-name validation tests.")
