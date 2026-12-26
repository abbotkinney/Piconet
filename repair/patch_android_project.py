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


# Repair the signed HELLO/CHALLENGE/RESPONSE exchange. The previous parser used
# impossible minimum lengths and compared the verifier nonce with the prover nonce.
handshake_path = root / "app/src/main/java/org/lweb/launcher/LwebHandshake.java"
handshake = handshake_path.read_text(encoding="utf-8")

def hs_replace(old: str, new: str, label: str) -> None:
    global handshake
    count = handshake.count(old)
    if count != 1:
        raise SystemExit(f"handshake {label}: expected exactly one match, found {count}")
    handshake = handshake.replace(old, new, 1)

hs_replace(
    "import java.security.SecureRandom;\n",
    "import java.security.SecureRandom;\nimport java.util.Arrays;\nimport java.util.function.LongSupplier;\n",
    "testable dependencies",
)
hs_replace(
    "    private final Context context;\n    private final byte[] nodeId;\n    private final byte[] publicKey;\n    private final byte[] privateKey;\n    private final SecureRandom random = new SecureRandom();\n    private byte[] verifierNonce;\n    private long sequence = 1;\n    private byte[] challengeTranscript;\n    private byte[] challengePath;\n",
    "    private final byte[] nodeId;\n    private final byte[] publicKey;\n    private final byte[] privateKey;\n    private final SecureRandom random;\n    private final LongSupplier clock;\n    private byte[] peerNodeId;\n    private byte[] peerPublicKey;\n    private byte[] verifierNonce;\n    private long sequence = 1;\n    private byte[] challengeTranscript;\n    private byte[] challengePath;\n    private long challengeExpiryMillis;\n",
    "handshake state",
)
hs_replace(
    "    public LwebHandshake(Context context) {\n        this.context = context.getApplicationContext();\n        this.nodeId = LwebIdentity.nodeIdBytes(context);\n        this.publicKey = LwebIdentity.getPublicKey(context);\n        this.privateKey = LwebIdentity.getPrivateKey(context);\n    }\n",
    "    public LwebHandshake(Context context) {\n        this(LwebIdentity.nodeIdBytes(context), LwebIdentity.getPublicKey(context), LwebIdentity.getPrivateKey(context), new SecureRandom(), System::currentTimeMillis);\n    }\n\n"
    "    LwebHandshake(byte[] nodeId, byte[] publicKey, byte[] privateKey, SecureRandom random, LongSupplier clock) {\n"
    "        if (nodeId == null || nodeId.length != 16 || publicKey == null || publicKey.length != 32 || privateKey == null || privateKey.length != 32 || random == null || clock == null)\n"
    "            throw new IllegalArgumentException(\"invalid handshake configuration\");\n"
    "        if (!MessageDigest.isEqual(nodeId, hash16(publicKey))) throw new IllegalArgumentException(\"local identity mismatch\");\n"
    "        this.nodeId = nodeId.clone(); this.publicKey = publicKey.clone(); this.privateKey = privateKey.clone();\n"
    "        this.random = random; this.clock = clock;\n"
    "    }\n",
    "injectable handshake constructor",
)
hs_replace(".putLong(System.currentTimeMillis()).putInt(30)", ".putLong(clock.getAsLong()).putInt(30)", "clock source in HELLO")
hs_replace(
    "    public byte[] challenge(byte[] proverNodeId, String resourcePath) {\n"
    "        byte[] path = resourcePath.getBytes(StandardCharsets.UTF_8);\n",
    "    public byte[] acceptHello(byte[] message) {\n"
    "        if (message == null || message.length != 151 || (message[0] & 255) != HELLO) throw new IllegalArgumentException(\"malformed HELLO length or type\");\n"
    "        byte[] body = bodyWithoutSignature(message);\n"
    "        byte[] id = slice(body, 0, 16), key = slice(body, 16, 32);\n"
    "        if (body[48] != 0 || !MessageDigest.isEqual(id, hash16(key))) throw new IllegalArgumentException(\"malformed HELLO identity\");\n"
    "        byte[] transcript = transcript(HELLO, body);\n"
    "        byte[] signature = slice(message, message.length - 64, 64);\n"
    "        if (!Ed25519.verify(signature, 0, key, 0, transcript, 0, transcript.length)) throw new IllegalArgumentException(\"HELLO signature invalid\");\n"
    "        long issuedAt = ByteBuffer.wrap(body, 69, 8).order(ByteOrder.BIG_ENDIAN).getLong();\n"
    "        int lifetime = ByteBuffer.wrap(body, 77, 4).order(ByteOrder.BIG_ENDIAN).getInt();\n"
    "        long now = clock.getAsLong();\n"
    "        if (lifetime < 1 || lifetime > 120 || issuedAt > now + 30000L || now - issuedAt > lifetime * 1000L + 30000L) throw new IllegalArgumentException(\"HELLO timestamp invalid\");\n"
    "        if (MessageDigest.isEqual(id, nodeId)) throw new IllegalArgumentException(\"self connection rejected\");\n"
    "        if (peerNodeId != null && !MessageDigest.isEqual(peerNodeId, id)) throw new IllegalArgumentException(\"peer identity changed during handshake\");\n"
    "        peerNodeId = id; peerPublicKey = key;\n"
    "        return id.clone();\n"
    "    }\n\n"
    "    public byte[] getPeerNodeId() { return peerNodeId == null ? null : peerNodeId.clone(); }\n\n"
    "    public byte[] challenge(byte[] proverNodeId, String resourcePath) {\n"
    "        if (peerNodeId == null || proverNodeId == null || !MessageDigest.isEqual(peerNodeId, proverNodeId)) throw new IllegalArgumentException(\"challenge peer does not match signed HELLO\");\n"
    "        byte[] path = resourcePath.getBytes(StandardCharsets.UTF_8);\n",
    "signed HELLO verification and peer pinning",
)
hs_replace(
    "        long now = System.currentTimeMillis();\n"
    "        ByteBuffer body = ByteBuffer.allocate(49 + 16 + 16 + 8 + 8 + 1 + 1 + path.length + 8).order(ByteOrder.BIG_ENDIAN);\n"
    "        body.put(nodeId).put(publicKey).put((byte) 0).put(verifierNonce).put(proverNodeId)\n"
    "                .putLong(now).putLong(now + 30_000).put((byte) 1).put((byte) path.length).put(path).putLong(sequence++);\n"
    "        challengeTranscript = body.array(); challengePath = path;\n",
    "        long now = clock.getAsLong();\n"
    "        challengeExpiryMillis = Math.addExact(now, 30_000L);\n"
    "        ByteBuffer body = ByteBuffer.allocate(49 + 16 + 16 + 8 + 8 + 1 + 1 + path.length + 8).order(ByteOrder.BIG_ENDIAN);\n"
    "        body.put(nodeId).put(publicKey).put((byte) 0).put(verifierNonce).put(proverNodeId)\n"
    "                .putLong(now).putLong(challengeExpiryMillis).put((byte) 1).put((byte) path.length).put(path).putLong(sequence++);\n"
    "        challengeTranscript = transcript(CHALLENGE, body.array()); challengePath = path.clone();\n",
    "challenge transcript and expiry",
)
hs_replace("        return signed(CHALLENGE, challengeTranscript);", "        return signed(CHALLENGE, body.array());", "avoid double transcript")
hs_replace(
    "        byte[] path = resourcePath.getBytes(StandardCharsets.UTF_8);\n        if (path.length < 1 || path.length > 64) throw new IllegalArgumentException(\"resource path length\");\n",
    "        if (resourcePath == null) throw new IllegalArgumentException(\"resource path required\");\n"
    "        byte[] path = resourcePath.getBytes(StandardCharsets.UTF_8);\n"
    "        if (path.length < 1 || path.length > 64 || !resourcePath.startsWith(\"/\")) throw new IllegalArgumentException(\"resource path length or prefix\");\n"
    "        for (String part : resourcePath.split(\"/\", -1)) if (\"..\".equals(part)) throw new IllegalArgumentException(\"resource path traversal\");\n"
    "        for (byte value : path) if ((value & 255) < 0x21 || (value & 255) > 0x7e) throw new IllegalArgumentException(\"resource path must be visible ASCII\");\n",
    "validate challenge path",
)
start = handshake.index("    public byte[] response(byte[] challengeMessage) {")
end = handshake.index("    public boolean verifyResponse(", start)
handshake = handshake[:start] + """    public byte[] response(byte[] challengeMessage) {
        if (challengeMessage == null || challengeMessage.length < 173 || (challengeMessage[0] & 255) != CHALLENGE)
            throw new IllegalArgumentException("malformed challenge length or type");
        byte[] body = bodyWithoutSignature(challengeMessage);
        byte[] verifierId = slice(body, 0, 16), verifierPublic = slice(body, 16, 32);
        if (body[48] != 0 || !MessageDigest.isEqual(verifierId, hash16(verifierPublic)))
            throw new IllegalArgumentException("challenge identity mismatch");
        if (peerNodeId == null || !MessageDigest.isEqual(peerNodeId, verifierId)
                || !MessageDigest.isEqual(peerPublicKey, verifierPublic))
            throw new IllegalArgumentException("challenge signer is not the signed HELLO peer");
        byte[] challengeTranscript = transcript(CHALLENGE, body);
        byte[] challengeSignature = slice(challengeMessage, challengeMessage.length - 64, 64);
        if (!Ed25519.verify(challengeSignature, 0, verifierPublic, 0, challengeTranscript, 0, challengeTranscript.length))
            throw new IllegalArgumentException("challenge signature invalid");
        if (!MessageDigest.isEqual(slice(body, 65, 16), nodeId))
            throw new IllegalArgumentException("challenge is for another node");
        int pathLength = body[98] & 255;
        if (pathLength < 1 || pathLength > 64 || body.length != 107 + pathLength)
            throw new IllegalArgumentException("challenge path length invalid");
        byte[] path = slice(body, 99, pathLength);
        String pathText = new String(path, StandardCharsets.US_ASCII);
        if (!Arrays.equals(path, pathText.getBytes(StandardCharsets.US_ASCII)) || !pathText.startsWith("/") || pathText.contains(".."))
            throw new IllegalArgumentException("challenge path invalid");
        long issuedAt = ByteBuffer.wrap(body, 81, 8).order(ByteOrder.BIG_ENDIAN).getLong();
        long expiresAt = ByteBuffer.wrap(body, 89, 8).order(ByteOrder.BIG_ENDIAN).getLong();
        long now = clock.getAsLong();
        if (issuedAt > now + 30_000L || expiresAt <= now || expiresAt <= issuedAt || expiresAt - issuedAt > 60_000L)
            throw new IllegalArgumentException("challenge expired or timestamp invalid");
        if ((body[97] & 255) != 1) throw new IllegalArgumentException("challenge transport invalid");
        long challengeSequence = ByteBuffer.wrap(body, 99 + pathLength, 8).order(ByteOrder.BIG_ENDIAN).getLong();
        if (challengeSequence < 1) throw new IllegalArgumentException("challenge sequence invalid");

        byte[] proverNonce = new byte[16]; random.nextBytes(proverNonce);
        byte[] challengeHash;
        try { challengeHash = MessageDigest.getInstance("SHA-256").digest(challengeTranscript); }
        catch (Exception error) { throw new IllegalStateException("SHA-256 unavailable", error); }
        ByteBuffer response = ByteBuffer.allocate(49 + 16 + 16 + 8 + 8 + 32 + 1 + 1 + pathLength).order(ByteOrder.BIG_ENDIAN);
        response.put(nodeId).put(publicKey).put((byte) 0).put(verifierId).put(proverNonce)
                .putLong(now).putLong(expiresAt).put(challengeHash).put((byte) 0).put((byte) pathLength).put(path);
        return signed(RESPONSE, response.array());
    }

""" + handshake[end:]
start = handshake.index("    public boolean verifyResponse(")
end = handshake.index("    public static byte[] nodeIdFromMessage(", start)
handshake = handshake[:start] + """    public boolean verifyResponse(byte[] responseMessage, byte[] expectedProverId) {
        if (challengeTranscript == null || challengePath == null || peerNodeId == null
                || responseMessage == null || responseMessage.length < 197
                || (responseMessage[0] & 255) != RESPONSE || expectedProverId == null) return false;
        try {
            byte[] body = bodyWithoutSignature(responseMessage);
            byte[] proverId = slice(body, 0, 16), proverPublic = slice(body, 16, 32);
            if (body[48] != 0 || !MessageDigest.isEqual(proverId, hash16(proverPublic))
                    || !MessageDigest.isEqual(proverId, expectedProverId)
                    || !MessageDigest.isEqual(proverId, peerNodeId)
                    || !MessageDigest.isEqual(proverPublic, peerPublicKey)) return false;
            if (!MessageDigest.isEqual(slice(body, 49, 16), nodeId)) return false;
            int pathLength = body[130] & 255;
            if (pathLength < 1 || pathLength > 64 || body.length != 131 + pathLength) return false;
            if ((body[129] & 255) != 0 || !MessageDigest.isEqual(slice(body, 131, pathLength), challengePath)) return false;
            byte[] expectedHash;
            try { expectedHash = MessageDigest.getInstance("SHA-256").digest(challengeTranscript); }
            catch (Exception error) { throw new IllegalStateException("SHA-256 unavailable", error); }
            if (!MessageDigest.isEqual(slice(body, 97, 32), expectedHash)) return false;
            long expiresAt = ByteBuffer.wrap(body, 89, 8).order(ByteOrder.BIG_ENDIAN).getLong();
            long responseTime = ByteBuffer.wrap(body, 81, 8).order(ByteOrder.BIG_ENDIAN).getLong();
            long now = clock.getAsLong();
            if (expiresAt != challengeExpiryMillis || now > expiresAt || responseTime > now + 30_000L || responseTime > expiresAt) return false;
            byte[] signature = slice(responseMessage, responseMessage.length - 64, 64);
            byte[] signedTranscript = transcript(RESPONSE, body);
            if (!Ed25519.verify(signature, 0, proverPublic, 0, signedTranscript, 0, signedTranscript.length)) return false;
            verifierNonce = null; challengeTranscript = null; challengePath = null; challengeExpiryMillis = 0;
            return true;
        } catch (IllegalArgumentException error) {
            return false;
        }
    }

""" + handshake[end:]
handshake_path.write_text(handshake, encoding="utf-8")

# The GATT server must acknowledge CCCD writes and only notify subscribed peers.
ble_path = root / "app/src/main/java/org/lweb/launcher/LwebBleController.java"
ble_source = ble_path.read_text(encoding="utf-8")

def ble_replace(old: str, new: str, label: str) -> None:
    global ble_source
    count = ble_source.count(old)
    if count != 1:
        raise SystemExit(f"BLE {label}: expected exactly one match, found {count}")
    ble_source = ble_source.replace(old, new, 1)

ble_replace(
    "import java.util.HashSet;\nimport java.util.Set;\n",
    "import java.util.HashSet;\nimport java.util.Set;\nimport java.util.Arrays;\nimport java.util.Collections;\nimport java.util.concurrent.ConcurrentHashMap;\n",
    "subscription imports",
)
ble_replace(
    "    private BluetoothDevice serverPeer;\n",
    "    private BluetoothDevice serverPeer;\n    private final Set<String> subscribedPeers = Collections.newSetFromMap(new ConcurrentHashMap<>());\n",
    "subscription state",
)
ble_replace(
    '                if (newState == BluetoothProfile.STATE_CONNECTED) { serverPeer = device; status("BLE state: peripheral connected from " + device.getAddress()); }\n'
    '                if (newState == BluetoothProfile.STATE_DISCONNECTED) status("BLE state: peripheral disconnected");\n',
    '                if (newState == BluetoothProfile.STATE_CONNECTED) {\n'
    '                    if (serverPeer != null && !serverPeer.getAddress().equals(device.getAddress())) {\n'
    '                        status("BLE state: rejecting concurrent peripheral peer; one peer per GATT server session");\n'
    '                        gattServer.cancelConnection(device);\n'
    '                        return;\n'
    '                    }\n'
    '                    serverPeer = device;\n'
    '                    handshake = new LwebHandshake(context);\n'
    '                    status("BLE state: peripheral connected from " + device.getAddress());\n'
    '                } else if (newState == BluetoothProfile.STATE_DISCONNECTED) {\n'
    '                    subscribedPeers.remove(device.getAddress());\n'
    '                    if (serverPeer != null && serverPeer.getAddress().equals(device.getAddress())) { serverPeer = null; handshake = null; }\n'
    '                    status("BLE state: peripheral disconnected");\n'
    '                }\n',
    "per-peer server handshake lifecycle",
)
ble_replace(
    '            @Override public void onCharacteristicWriteRequest(BluetoothDevice device, int requestId, BluetoothGattCharacteristic characteristic, boolean preparedWrite, boolean responseNeeded, int offset, byte[] value) {\n',
    '''            @Override public void onDescriptorWriteRequest(BluetoothDevice device, int requestId,
                    BluetoothGattDescriptor descriptor, boolean preparedWrite, boolean responseNeeded,
                    int offset, byte[] value) {
                int result = BluetoothGatt.GATT_SUCCESS;
                if (preparedWrite || offset != 0 || descriptor == null || !CCCD_UUID.equals(descriptor.getUuid())
                        || value == null || (!Arrays.equals(value, BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE)
                        && !Arrays.equals(value, BluetoothGattDescriptor.DISABLE_NOTIFICATION_VALUE))) {
                    result = BluetoothGatt.GATT_REQUEST_NOT_SUPPORTED;
                } else {
                    descriptor.setValue(value);
                    if (Arrays.equals(value, BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE)) subscribedPeers.add(device.getAddress());
                    else subscribedPeers.remove(device.getAddress());
                }
                if (responseNeeded) gattServer.sendResponse(device, requestId, result, 0, null);
            }
            @Override public void onCharacteristicWriteRequest(BluetoothDevice device, int requestId, BluetoothGattCharacteristic characteristic, boolean preparedWrite, boolean responseNeeded, int offset, byte[] value) {
''',
    "CCCD write handling",
)
ble_replace(
    '                    if ((value[0] & 0xff) == LwebHandshake.HELLO) {\n                        status("Lweb handshake: HELLO received; sending HELLO"); notifyPeer(device, handshake.hello());\n',
    '                    if ((value[0] & 0xff) == LwebHandshake.HELLO) {\n                        byte[] peerId = handshake.acceptHello(value);\n                        status("Lweb handshake: signed HELLO verified for " + nodeIdText(peerId) + "; sending HELLO");\n                        notifyPeer(device, handshake.hello());\n',
    "verify peripheral HELLO",
)
ble_replace(
    '                byte[] peerNodeIdBytes = LwebHandshake.nodeIdFromMessage(value);\n',
    '                byte[] peerNodeIdBytes = handshake.acceptHello(value);\n',
    "verify central HELLO",
)
ble_replace(
    '                boolean valid = handshake.verifyResponse(value, LwebHandshake.nodeIdFromMessage(value));\n'
    '                status(valid ? "Lweb handshake: AUTHENTICATED · fresh Ed25519 challenge passed" : "Lweb handshake: RESPONSE signature rejected");\n',
    '                boolean valid = handshake.verifyResponse(value, handshake.getPeerNodeId());\n'
    '                if (valid) { expectedTargetMatched = true; status("Lweb handshake: AUTHENTICATED · fresh Ed25519 challenge passed"); }\n'
    '                else { status("Lweb handshake: RESPONSE signature rejected; closing untrusted connection"); g.disconnect(); }\n',
    "bind response to verified peer",
)
ble_replace(
    '    @SuppressLint("MissingPermission") private void notifyPeer(BluetoothDevice device, byte[] value) { serverControl.setValue(value); gattServer.notifyCharacteristicChanged(device, serverControl, false, value); }\n',
    '''    @SuppressLint("MissingPermission") private void notifyPeer(BluetoothDevice device, byte[] value) {
        if (gattServer == null || serverControl == null || !subscribedPeers.contains(device.getAddress())) {
            status("BLE notify skipped: peer has not enabled the control-characteristic subscription");
            return;
        }
        serverControl.setValue(value);
        if (Build.VERSION.SDK_INT >= 33) {
            int result = gattServer.notifyCharacteristicChanged(device, serverControl, false, value);
            if (result != 0) status("BLE notify failed with status " + result);
        } else {
            boolean queued = gattServer.notifyCharacteristicChanged(device, serverControl, false);
            if (!queued) status("BLE notify could not be queued");
        }
    }
''',
    "API-compatible subscribed notifications",
)
ble_path.write_text(ble_source, encoding="utf-8")

handshake_test = root / "app/src/test/java/org/lweb/launcher/LwebHandshakeTest.java"
handshake_test.write_text("""package org.lweb.launcher;

import static org.junit.Assert.*;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.concurrent.atomic.AtomicLong;
import org.bouncycastle.math.ec.rfc8032.Ed25519;
import org.junit.Test;

public class LwebHandshakeTest {
    private static final class Identity {
        final byte[] privateKey = new byte[32], publicKey = new byte[32], nodeId = new byte[16];
        Identity(int seed) {
            for (int i = 0; i < privateKey.length; i++) privateKey[i] = (byte) (seed + i);
            Ed25519.generatePublicKey(privateKey, 0, publicKey, 0);
            try { System.arraycopy(MessageDigest.getInstance("SHA-256").digest(publicKey), 0, nodeId, 0, 16); }
            catch (Exception error) { throw new AssertionError(error); }
        }
        LwebHandshake handshake(AtomicLong clock) {
            return new LwebHandshake(nodeId, publicKey, privateKey, new SecureRandom(), clock::get);
        }
    }

    @Test public void signedHelloChallengeResponseAuthenticatesBothIdentities() {
        AtomicLong clock = new AtomicLong(1_700_000_000_000L);
        Identity alice = new Identity(1), bob = new Identity(41);
        LwebHandshake a = alice.handshake(clock), b = bob.handshake(clock);
        assertArrayEquals(alice.nodeId, b.acceptHello(a.hello()));
        assertArrayEquals(bob.nodeId, a.acceptHello(b.hello()));
        byte[] response = b.response(a.challenge(bob.nodeId, "/status"));
        assertTrue(a.verifyResponse(response, bob.nodeId));
        assertFalse(a.verifyResponse(response, bob.nodeId));
    }

    @Test public void helloRejectsAlteredSignatureAndIdentity() {
        AtomicLong clock = new AtomicLong(1_700_000_000_000L);
        Identity alice = new Identity(2), bob = new Identity(52);
        byte[] signature = alice.handshake(clock).hello(); signature[signature.length - 1] ^= 1;
        assertThrows(IllegalArgumentException.class, () -> bob.handshake(clock).acceptHello(signature));
        byte[] identity = alice.handshake(clock).hello(); identity[1] ^= 1;
        assertThrows(IllegalArgumentException.class, () -> bob.handshake(clock).acceptHello(identity));
    }

    @Test public void challengeCannotTargetAnIdentityOtherThanVerifiedHelloPeer() {
        AtomicLong clock = new AtomicLong(1_700_000_000_000L);
        Identity alice = new Identity(3), bob = new Identity(63), mallory = new Identity(83);
        LwebHandshake a = alice.handshake(clock);
        a.acceptHello(bob.handshake(clock).hello());
        assertThrows(IllegalArgumentException.class, () -> a.challenge(mallory.nodeId, "/status"));
    }

    @Test public void challengeRejectsTamperingAndExpiry() {
        AtomicLong clock = new AtomicLong(1_700_000_000_000L);
        Identity alice = new Identity(4), bob = new Identity(74);
        LwebHandshake a = alice.handshake(clock), b = bob.handshake(clock);
        b.acceptHello(a.hello()); a.acceptHello(b.hello());
        byte[] altered = a.challenge(bob.nodeId, "/status"); altered[20] ^= 1;
        assertThrows(IllegalArgumentException.class, () -> b.response(altered));
        byte[] expired = a.challenge(bob.nodeId, "/status");
        clock.addAndGet(31_000L);
        assertThrows(IllegalArgumentException.class, () -> b.response(expired));
    }

    @Test public void responseMustBindToChallengeAndExpectedPeer() {
        AtomicLong clock = new AtomicLong(1_700_000_000_000L);
        Identity alice = new Identity(5), bob = new Identity(95), mallory = new Identity(115);
        LwebHandshake a = alice.handshake(clock), b = bob.handshake(clock);
        a.acceptHello(b.hello()); b.acceptHello(a.hello());
        byte[] response = b.response(a.challenge(bob.nodeId, "/status"));
        byte[] altered = response.clone(); altered[100] ^= 1;
        assertFalse(a.verifyResponse(altered, bob.nodeId));
        assertFalse(a.verifyResponse(response, mallory.nodeId));
        assertTrue(a.verifyResponse(response, bob.nodeId));
    }

    @Test public void malformedPathsAreRejected() {
        AtomicLong clock = new AtomicLong(1_700_000_000_000L);
        Identity alice = new Identity(6), bob = new Identity(126);
        LwebHandshake a = alice.handshake(clock);
        a.acceptHello(bob.handshake(clock).hello());
        assertThrows(IllegalArgumentException.class, () -> a.challenge(bob.nodeId, "/../private"));
        assertThrows(IllegalArgumentException.class, () -> a.challenge(bob.nodeId, "/bad path"));
    }
}
""", encoding="utf-8")

print("Applied signed handshake validation, peer binding, GATT notification subscription handling, and handshake regression tests.")


# Publish authenticated BLE peer lifecycle to the room model and Peers screen.
handshake = handshake_path.read_text(encoding="utf-8")
needle = "    public byte[] getPeerNodeId() { return peerNodeId == null ? null : peerNodeId.clone(); }\n"
if handshake.count(needle) != 1:
    raise SystemExit("handshake peer ID accessor not found exactly once")
handshake = handshake.replace(needle, needle + "    public byte[] getPeerPublicKey() { return peerPublicKey == null ? null : peerPublicKey.clone(); }\n", 1)
handshake_path.write_text(handshake, encoding="utf-8")

ble_source = ble_path.read_text(encoding="utf-8")
def ble_replace_lifecycle(old: str, new: str, label: str) -> None:
    global ble_source
    count = ble_source.count(old)
    if count != 1:
        raise SystemExit(f"BLE lifecycle {label}: expected exactly one match, found {count}")
    ble_source = ble_source.replace(old, new, 1)

ble_replace_lifecycle(
    "    public interface Listener { void onStatus(String message); }\n",
    "    public interface Listener {\n"
    "        void onStatus(String message);\n"
    "        default void onPeerAuthenticated(String nodeId, byte[] publicKey, String address) {}\n"
    "        default void onPeerDisconnected(String address) {}\n"
    "    }\n",
    "listener callbacks",
)
ble_replace_lifecycle(
    "    private final Set<String> subscribedPeers = Collections.newSetFromMap(new ConcurrentHashMap<>());\n",
    "    private final Set<String> subscribedPeers = Collections.newSetFromMap(new ConcurrentHashMap<>());\n"
    "    private final Set<String> authenticatedAddresses = Collections.newSetFromMap(new ConcurrentHashMap<>());\n",
    "authenticated address state",
)
ble_replace_lifecycle(
    "    private void status(String message) { if (listener != null) listener.onStatus(message); }\n",
    "    private void status(String message) { if (listener != null) listener.onStatus(message); }\n"
    "    @SuppressLint(\"MissingPermission\") private void peerAuthenticated(BluetoothDevice device) {\n"
    "        if (handshake == null || listener == null) return;\n"
    "        byte[] peerId = handshake.getPeerNodeId(), peerKey = handshake.getPeerPublicKey();\n"
    "        if (peerId == null || peerKey == null) return;\n"
    "        String address = device.getAddress();\n"
    "        if (authenticatedAddresses.add(address)) listener.onPeerAuthenticated(nodeIdText(peerId), peerKey, address);\n"
    "    }\n",
    "authenticated peer callback",
)
ble_replace_lifecycle(
    '                    if (serverPeer != null && serverPeer.getAddress().equals(device.getAddress())) { serverPeer = null; handshake = null; }\n'
    '                    status("BLE state: peripheral disconnected");\n',
    '                    if (serverPeer != null && serverPeer.getAddress().equals(device.getAddress())) { serverPeer = null; handshake = null; }\n'
    '                    if (authenticatedAddresses.remove(device.getAddress()) && listener != null) listener.onPeerDisconnected(device.getAddress());\n'
    '                    status("BLE state: peripheral disconnected");\n',
    "peripheral disconnect event",
)
ble_replace_lifecycle(
    '                        notifyPeer(device, handshake.hello());\n',
    '                        notifyPeer(device, handshake.hello());\n',
    "peripheral HELLO notification call",
)
ble_replace_lifecycle(
    '                        notifyPeer(device, handshake.response(value));\n'
    '                        status("Lweb handshake: RESPONSE sent; authenticated encounter in progress");\n',
    '                        byte[] response = handshake.response(value);\n'
    '                        notifyPeer(device, response);\n'
    '                        peerAuthenticated(device);\n'
    '                        status("Lweb peripheralHandshake: RESPONSE sent; authenticated encounter established");\n',
    "peripheral authenticated event",
)
ble_replace_lifecycle(
    '                    status("GATT state: disconnected (code " + statusCode + ")");\n'
    '                    if (expectedTargetNodeId != null && !expectedTargetMatched) {\n',
    '                    status("GATT state: disconnected (code " + statusCode + ")");\n'
    '                    if (authenticatedAddresses.remove(g.getDevice().getAddress()) && listener != null) listener.onPeerDisconnected(g.getDevice().getAddress());\n'
    '                    if (expectedTargetNodeId != null && !expectedTargetMatched) {\n',
    "central disconnect event",
)
ble_replace_lifecycle(
    '                if (valid) { expectedTargetMatched = true; status("Lweb handshake: AUTHENTICATED · fresh Ed25519 challenge passed"); }\n',
    '                if (valid) { expectedTargetMatched = true; peerAuthenticated(g.getDevice()); status("Lweb handshake: AUTHENTICATED · fresh Ed25519 challenge passed"); }\n',
    "central authenticated event",
)
ble_replace_lifecycle(
    "    @SuppressLint(\"MissingPermission\") public void close() { if (scanner != null && activeScanCallback != null) scanner.stopScan(activeScanCallback); if (gatt != null) gatt.close(); if (gattServer != null) gattServer.close(); }\n",
    "    @SuppressLint(\"MissingPermission\") public void close() {\n"
    "        if (scanner != null && activeScanCallback != null) scanner.stopScan(activeScanCallback);\n"
    "        if (gatt != null) { gatt.disconnect(); gatt.close(); gatt = null; }\n"
    "        if (gattServer != null) { gattServer.close(); gattServer = null; }\n"
    "        if (listener != null) for (String address : new HashSet<>(authenticatedAddresses)) listener.onPeerDisconnected(address);\n"
    "        authenticatedAddresses.clear(); subscribedPeers.clear(); serverPeer = null; handshake = null;\n"
    "    }\n",
    "BLE resource cleanup",
)
ble_path.write_text(ble_source, encoding="utf-8")

main_path = root / "app/src/main/java/org/lweb/launcher/MainActivity.java"
main = main_path.read_text(encoding="utf-8")
def main_replace_lifecycle(old: str, new: str, label: str) -> None:
    global main
    count = main.count(old)
    if count != 1:
        raise SystemExit(f"UI lifecycle {label}: expected exactly one match, found {count}")
    main = main.replace(old, new, 1)

main_replace_lifecycle(
    "    private PeerNameStore peerNameStore;\n",
    "    private PeerNameStore peerNameStore;\n"
    "    private LinearLayout authenticatedPeerList;\n"
    "    private final Map<String, String> activePeerAddresses = new HashMap<>();\n"
    "    private final Map<String, String> activePeerNodeIds = new HashMap<>();\n",
    "authenticated peer UI state",
)
old_empty = """        TextView empty = label("No authenticated peers yet. Open Scan to find a nearby device, then tap its card.\\n\\nAn advertisement is only an observation. A peer appears here after the Ed25519 handshake succeeds.", 14, MUTED);
        empty.setPadding(18, 24, 18, 24); empty.setBackground(card(PANEL)); page.addView(empty);"""
new_empty = """        authenticatedPeerList = new LinearLayout(this); authenticatedPeerList.setOrientation(LinearLayout.VERTICAL);
        page.addView(authenticatedPeerList);
        renderAuthenticatedPeers();"""
main_replace_lifecycle(old_empty, new_empty, "peers page placeholder")
old_get_ble = """    private LwebBleController getBle() { if (ble == null) { ble = new LwebBleController(this, LwebIdentity.getOrCreateNodeId(this)); ble.setListener(this::append); } return ble; }"""
new_get_ble = """    private LwebBleController getBle() {
        if (ble == null) {
            ble = new LwebBleController(this, LwebIdentity.getOrCreateNodeId(this));
            ble.setListener(new LwebBleController.Listener() {
                @Override public void onStatus(String message) { runOnUiThread(() -> append(message)); }
                @Override public void onPeerAuthenticated(String nodeId, byte[] publicKey, String address) {
                    byte[] keyCopy = publicKey.clone();
                    runOnUiThread(() -> addAuthenticatedPeer(nodeId, keyCopy, address));
                }
                @Override public void onPeerDisconnected(String address) {
                    runOnUiThread(() -> removeAuthenticatedPeer(address));
                }
            });
        }
        return ble;
    }

    private void addAuthenticatedPeer(String nodeId, byte[] publicKey, String address) {
        if (roomManager == null || nodeId == null || publicKey == null || address == null) return;
        String previousAddress = activePeerAddresses.get(nodeId);
        if (previousAddress == null) {
            boolean joined = roomManager.joinAuthenticated(nodeId, Base64.encodeToString(publicKey, Base64.NO_WRAP),
                    true, "AUTHENTICATED", "BLE");
            if (!joined) {
                append("Peer " + nodeId + " authenticated but was not admitted to this room (capacity, duplicate, or cooldown).");
                return;
            }
        } else if (!previousAddress.equals(address)) {
            activePeerNodeIds.remove(previousAddress);
        }
        activePeerAddresses.put(nodeId, address);
        activePeerNodeIds.put(address, nodeId);
        refreshRoomStatus();
        renderAuthenticatedPeers();
        append("Authenticated BLE peer joined: " + nodeId + " (" + address + ").");
    }

    private void removeAuthenticatedPeer(String address) {
        String nodeId = activePeerNodeIds.remove(address);
        if (nodeId != null) {
            activePeerAddresses.remove(nodeId);
            if (roomManager != null) roomManager.leave(nodeId);
            refreshRoomStatus();
            renderAuthenticatedPeers();
            append("BLE peer disconnected: " + nodeId);
        }
    }

    private void renderAuthenticatedPeers() {
        if (authenticatedPeerList == null) return;
        authenticatedPeerList.removeAllViews();
        if (activePeerAddresses.isEmpty()) {
            TextView empty = label("No authenticated BLE peers yet. Scan and complete the signed handshake to add a peer.", 14, MUTED);
            empty.setPadding(18, 24, 18, 24); empty.setBackground(card(PANEL)); authenticatedPeerList.addView(empty);
            return;
        }
        for (Map.Entry<String, String> entry : activePeerAddresses.entrySet()) {
            String nodeId = entry.getKey(), address = entry.getValue();
            String fallback = "Peer " + nodeId.substring(0, Math.min(8, nodeId.length()));
            String friendly = peerNameStore.getName(address, fallback);
            LinearLayout row = new LinearLayout(this); row.setOrientation(LinearLayout.VERTICAL);
            row.setPadding(16, 14, 16, 14); row.setBackground(card(PANEL));
            TextView title = label(friendly, 17, TEXT); title.setTypeface(Typeface.DEFAULT_BOLD); row.addView(title);
            TextView details = label("AUTHENTICATED · BLE\\nNODE  " + nodeId + "\\nADDR  " + address, 11, MUTED);
            details.setTypeface(Typeface.MONOSPACE); row.addView(details);
            Button rename = button("EDIT LOCAL NAME", ACCENT);
            rename.setOnClickListener(v -> editPeerNameAddress(address, fallback));
            row.addView(rename, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 44));
            LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            params.setMargins(0, 8, 0, 8); authenticatedPeerList.addView(row, params);
        }
    }

    private void editPeerNameAddress(String address, String fallback) {
        EditText name = new EditText(this); name.setSingleLine(true); name.setTextColor(TEXT); name.setHintTextColor(MUTED);
        name.setHint("Friendly name"); String alias = peerNameStore.getAlias(address);
        if (alias != null) name.setText(alias); else name.setText(fallback);
        new AlertDialog.Builder(this).setTitle("Name this peer on this phone").setView(name)
                .setPositiveButton("SAVE", (dialog, which) -> {
                    try { peerNameStore.setName(address, name.getText().toString()); renderAuthenticatedPeers(); }
                    catch (IllegalArgumentException error) { append("Name not saved: " + error.getMessage()); }
                }).setNeutralButton("RESET", (dialog, which) -> { peerNameStore.setName(address, ""); renderAuthenticatedPeers(); })
                .setNegativeButton("CANCEL", null).show();
    }"""
main_replace_lifecycle(old_get_ble, new_get_ble, "BLE listener integration")
main_path.write_text(main, encoding="utf-8")

print("Connected successful BLE authentication/disconnect events to room membership and the live Peers screen.")


# Separate incoming-peripheral and outgoing-central handshakes. A mesh node may
# advertise while initiating a connection; sharing one mutable handshake races identities.
ble_source = ble_path.read_text(encoding="utf-8")
def ble_replace_roles(old: str, new: str, label: str) -> None:
    global ble_source
    count = ble_source.count(old)
    if count != 1:
        raise SystemExit(f"BLE role isolation {label}: expected exactly one match, found {count}")
    ble_source = ble_source.replace(old, new, 1)

ble_replace_roles(
    "    private LwebHandshake handshake;\n",
    "    private LwebHandshake peripheralHandshake;\n    private LwebHandshake centralHandshake;\n",
    "separate handshake fields",
)
start = ble_source.index("    public void startPeripheral() {")
end = ble_source.index("    private final class AdvertiserCallback", start)
server_region = ble_source[start:end].replace("handshake", "peripheralHandshake")
server_region = server_region.replace("peerAuthenticated(device);", "peerAuthenticated(device, peripheralHandshake);")
ble_source = ble_source[:start] + server_region + ble_source[end:]

start = ble_source.index("    private void connect(BluetoothDevice device) {")
end = ble_source.index("    private static String nodeIdText", start)
central_region = ble_source[start:end].replace("handshake", "centralHandshake")
ble_source = ble_source[:start] + central_region + ble_source[end:]

start = ble_source.index("    private void receiveCentral(")
end = ble_source.index("    @SuppressLint(\"MissingPermission\") private void write(", start)
central_receive = ble_source[start:end].replace("handshake", "centralHandshake")
central_receive = central_receive.replace("peerAuthenticated(g.getDevice());", "peerAuthenticated(g.getDevice(), centralHandshake);")
ble_source = ble_source[:start] + central_receive + ble_source[end:]

ble_replace_roles(
    "    @SuppressLint(\"MissingPermission\") private void peerAuthenticated(BluetoothDevice device) {\n"
    "        if (handshake == null || listener == null) return;\n"
    "        byte[] peerId = handshake.getPeerNodeId(), peerKey = handshake.getPeerPublicKey();\n"
    "        if (peerId == null || peerKey == null) return;\n"
    "        String address = device.getAddress();\n"
    "        if (authenticatedAddresses.add(address)) listener.onPeerAuthenticated(nodeIdText(peerId), peerKey, address);\n"
    "    }\n",
    "    @SuppressLint(\"MissingPermission\") private void peerAuthenticated(BluetoothDevice device, LwebHandshake session) {\n"
    "        if (session == null || listener == null) return;\n"
    "        byte[] peerId = session.getPeerNodeId(), peerKey = session.getPeerPublicKey();\n"
    "        if (peerId == null || peerKey == null) return;\n"
    "        String address = device.getAddress();\n"
    "        if (authenticatedAddresses.add(address)) listener.onPeerAuthenticated(nodeIdText(peerId), peerKey, address);\n"
    "    }\n",
    "session-scoped peer callback",
)
ble_replace_roles(
    "                    if (expectedTargetNodeId != null && !expectedTargetMatched) {\n",
    "                    if (gatt == g) { gatt = null; centralHandshake = null; }\n"
    "                    if (expectedTargetNodeId != null && !expectedTargetMatched) {\n",
    "central session cleanup",
)
ble_replace_roles(
    "        authenticatedAddresses.clear(); subscribedPeers.clear(); serverPeer = null; handshake = null;\n",
    "        authenticatedAddresses.clear(); subscribedPeers.clear(); serverPeer = null; peripheralHandshake = null; centralHandshake = null;\n",
    "close both roles",
)
ble_path.write_text(ble_source, encoding="utf-8")



# Treat a queued server notification as a required part of the GATT handshake.
ble_source = ble_path.read_text(encoding="utf-8")
def ble_replace_notify(old: str, new: str, label: str) -> None:
    global ble_source
    count = ble_source.count(old)
    if count != 1:
        raise SystemExit(f"BLE notification {label}: expected exactly one match, found {count}")
    ble_source = ble_source.replace(old, new, 1)

ble_replace_notify(
    "    @SuppressLint(\"MissingPermission\") private void notifyPeer(BluetoothDevice device, byte[] value) {\n"
    "        if (gattServer == null || serverControl == null || !subscribedPeers.contains(device.getAddress())) {\n"
    "            status(\"BLE notify skipped: peer has not enabled the control-characteristic subscription\");\n"
    "            return;\n"
    "        }\n"
    "        serverControl.setValue(value);\n"
    "        if (Build.VERSION.SDK_INT >= 33) {\n"
    "            int result = gattServer.notifyCharacteristicChanged(device, serverControl, false, value);\n"
    "            if (result != 0) status(\"BLE notify failed with status \" + result);\n"
    "        } else {\n"
    "            boolean queued = gattServer.notifyCharacteristicChanged(device, serverControl, false);\n"
    "            if (!queued) status(\"BLE notify could not be queued\");\n"
    "        }\n"
    "    }\n",
    "    @SuppressLint(\"MissingPermission\") private boolean notifyPeer(BluetoothDevice device, byte[] value) {\n"
    "        if (gattServer == null || serverControl == null || !subscribedPeers.contains(device.getAddress())) {\n"
    "            status(\"BLE notify skipped: peer has not enabled the control-characteristic subscription\");\n"
    "            return false;\n"
    "        }\n"
    "        serverControl.setValue(value);\n"
    "        if (Build.VERSION.SDK_INT >= 33) {\n"
    "            int result = gattServer.notifyCharacteristicChanged(device, serverControl, false, value);\n"
    "            if (result != 0) status(\"BLE notify failed with status \" + result);\n"
    "            return result == 0;\n"
    "        }\n"
    "        boolean queued = gattServer.notifyCharacteristicChanged(device, serverControl, false);\n"
    "        if (!queued) status(\"BLE notify could not be queued\");\n"
    "        return queued;\n"
    "    }\n",
    "boolean notification result",
)
ble_replace_notify(
    "                        notifyPeer(device, peripheralHandshake.hello());\n",
    "                        if (!notifyPeer(device, peripheralHandshake.hello())) { status(\"BLE HELLO notification failed; closing peer session\"); gattServer.cancelConnection(device); }\n",
    "HELLO notification failure",
)
ble_replace_notify(
    "                        notifyPeer(device, response);\n"
    "                        peerAuthenticated(device, peripheralHandshake);\n"
    "                        status(\"Lweb peripheralHandshake: RESPONSE sent; authenticated encounter established\");\n",
    "                        if (notifyPeer(device, response)) {\n"
    "                            peerAuthenticated(device, peripheralHandshake);\n"
    "                            status(\"Lweb handshake: RESPONSE queued; peer identity verified\");\n"
    "                        } else {\n"
    "                            status(\"BLE RESPONSE notification failed; closing peer session\");\n"
    "                            gattServer.cancelConnection(device);\n"
    "                        }\n",
    "RESPONSE notification failure",
)
ble_path.write_text(ble_source, encoding="utf-8")



# Bound room text frames and make incoming messages visible in the Session UI.
codec_path = root / "app/src/main/java/org/lweb/launcher/LwebRoomFrameCodec.java"
codec_path.write_text("""package org.lweb.launcher;

import java.io.ByteArrayOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

/** Strict UTF-8 newline framing with a hard memory bound for untrusted room peers. */
final class LwebRoomFrameCodec {
    static final int MAX_FRAME_BYTES = 4096;
    private LwebRoomFrameCodec() {}

    static byte[] encode(String message) {
        if (message == null || message.isEmpty()) throw new IllegalArgumentException("message must not be empty");
        validateCharacters(message);
        try {
            ByteBuffer encoded = StandardCharsets.UTF_8.newEncoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .encode(CharBuffer.wrap(message));
            if (encoded.remaining() > MAX_FRAME_BYTES) throw new IllegalArgumentException("message exceeds 4096 UTF-8 bytes");
            byte[] frame = new byte[encoded.remaining() + 1];
            encoded.get(frame, 0, frame.length - 1);
            frame[frame.length - 1] = (byte) '\\n';
            return frame;
        } catch (CharacterCodingException error) {
            throw new IllegalArgumentException("message is not valid Unicode", error);
        }
    }

    static byte[] readFrame(InputStream input) throws IOException {
        if (input == null) throw new IllegalArgumentException("input is required");
        ByteArrayOutputStream frame = new ByteArrayOutputStream();
        int value;
        while ((value = input.read()) != -1) {
            if (value == '\\n') return frame.toByteArray();
            if (frame.size() >= MAX_FRAME_BYTES) throw new IOException("room frame exceeds 4096 bytes");
            frame.write(value);
        }
        if (frame.size() == 0) return null;
        throw new EOFException("truncated room frame");
    }

    static String decode(byte[] bytes) throws IOException {
        if (bytes == null || bytes.length == 0 || bytes.length > MAX_FRAME_BYTES)
            throw new IOException("invalid room frame length");
        try {
            String message = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes)).toString();
            try { validateCharacters(message); }
            catch (IllegalArgumentException error) { throw new IOException("room frame contains control characters", error); }
            return message;
        } catch (CharacterCodingException error) {
            throw new IOException("room frame is not valid UTF-8", error);
        }
    }

    private static void validateCharacters(String message) {
        for (int i = 0; i < message.length(); i++) {
            if (Character.isISOControl(message.charAt(i)))
                throw new IllegalArgumentException("message cannot contain control characters");
        }
    }
}
""", encoding="utf-8")

socket_path = root / "app/src/main/java/org/lweb/launcher/LwebRoomSocket.java"
socket_path.write_text("""package org.lweb.launcher;

import android.net.Network;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.Inet6Address;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Single-peer, bounded text transport. Frames are plaintext and are not authenticated. */
public final class LwebRoomSocket {
    public static final int PORT = 38471;
    public interface Listener {
        void onStatus(String message);
        void onMessage(String message);
    }

    private final ExecutorService io = Executors.newFixedThreadPool(3);
    private final Listener listener;
    private volatile boolean running;
    private volatile boolean serverMode;
    private volatile ServerSocket server;
    private volatile Socket socket;
    private volatile OutputStream output;

    public LwebRoomSocket(Listener listener) { this.listener = listener; }

    public synchronized void startServer() { startServer(PORT); }

    public synchronized void startServer(int port) {
        if (running) { status("ROOM SOCKET: already started"); return; }
        if (port < 1 || port > 65535) { status("ROOM SOCKET: invalid port"); return; }
        running = true;
        serverMode = true;
        io.execute(() -> {
            try (ServerSocket listening = new ServerSocket()) {
                listening.setReuseAddress(true);
                listening.bind(new InetSocketAddress(port));
                server = listening;
                status("ROOM SOCKET LISTENING on port " + port);
                while (running) {
                    Socket incoming = listening.accept();
                    incoming.setTcpNoDelay(true);
                    accept(incoming);
                }
            } catch (IOException error) {
                if (running) status("ROOM SOCKET SERVER ERROR: " + error.getMessage());
            } finally {
                running = false;
                server = null;
            }
        });
    }

    public synchronized void connect(String host) {
        if (host == null || host.trim().isEmpty()) { status("ROOM SOCKET: peer address is empty"); return; }
        if (running) { status("ROOM SOCKET: a connection attempt or server is already active"); return; }
        running = true;
        serverMode = false;
        io.execute(() -> {
            Socket outgoing = new Socket();
            try {
                outgoing.connect(new InetSocketAddress(host, PORT), 8000);
                outgoing.setTcpNoDelay(true);
                accept(outgoing);
            } catch (IOException error) {
                closeQuietly(outgoing);
                running = false;
                status("ROOM SOCKET CONNECT FAILED: " + error.getMessage());
            }
        });
    }

    public synchronized void connect(Network network, Inet6Address address, int port) {
        if (network == null || address == null || port < 1 || port > 65535) {
            status("ROOM SOCKET: invalid Wi-Fi Aware peer endpoint"); return;
        }
        if (running) { status("ROOM SOCKET: a connection attempt or server is already active"); return; }
        running = true;
        serverMode = false;
        io.execute(() -> {
            Socket outgoing = new Socket();
            try {
                Socket networkSocket = network.getSocketFactory().createSocket();
                outgoing = networkSocket;
                outgoing.connect(new InetSocketAddress(address, port), 8000);
                outgoing.setTcpNoDelay(true);
                accept(outgoing);
            } catch (IOException error) {
                closeQuietly(outgoing);
                running = false;
                status("ROOM SOCKET AWARE CONNECT FAILED: " + error.getMessage());
            }
        });
    }

    private synchronized void accept(Socket incoming) throws IOException {
        if (!running) { incoming.close(); return; }
        if (socket != null && !socket.isClosed()) {
            status("ROOM SOCKET: rejecting an additional peer; this transport supports one peer at a time");
            incoming.close();
            return;
        }
        socket = incoming;
        output = incoming.getOutputStream();
        status("ROOM SOCKET CONNECTED: " + incoming.getRemoteSocketAddress());
        io.execute(() -> readLoop(incoming));
    }

    private void readLoop(Socket current) {
        try (InputStream input = current.getInputStream()) {
            while (running && current == socket) {
                byte[] frame = LwebRoomFrameCodec.readFrame(input);
                if (frame == null) break;
                String message = LwebRoomFrameCodec.decode(frame);
                if (listener != null) listener.onMessage(message);
            }
        } catch (IOException error) {
            if (running && current == socket) status("ROOM SOCKET DISCONNECTED: " + error.getMessage());
        } finally {
            synchronized (this) {
                if (socket == current) {
                    socket = null;
                    output = null;
                    closeQuietly(current);
                    if (!serverMode) running = false;
                }
            }
        }
    }

    public synchronized boolean send(String message) {
        if (!isConnected() || output == null) { status("ROOM SOCKET: not connected"); return false; }
        final byte[] frame;
        try { frame = LwebRoomFrameCodec.encode(message); }
        catch (IllegalArgumentException error) { status("ROOM SOCKET SEND REJECTED: " + error.getMessage()); return false; }
        try {
            output.write(frame);
            output.flush();
            status("SENT: " + message);
            return true;
        } catch (IOException error) {
            status("ROOM SOCKET SEND FAILED: " + error.getMessage());
            closeQuietly(socket);
            socket = null;
            output = null;
            if (!serverMode) running = false;
            return false;
        }
    }

    private void status(String message) { if (listener != null) listener.onStatus(message); }
    public boolean isConnected() {
        Socket current = socket;
        return current != null && current.isConnected() && !current.isClosed() && !current.isOutputShutdown();
    }

    public synchronized void close() {
        running = false;
        closeQuietly(server);
        closeQuietly(socket);
        server = null;
        socket = null;
        output = null;
        io.shutdownNow();
    }

    private static void closeQuietly(Socket value) {
        if (value != null) try { value.close(); } catch (IOException ignored) {}
    }
    private static void closeQuietly(ServerSocket value) {
        if (value != null) try { value.close(); } catch (IOException ignored) {}
    }
}
""", encoding="utf-8")

codec_test = root / "app/src/test/java/org/lweb/launcher/LwebRoomFrameCodecTest.java"
codec_test.write_text("""package org.lweb.launcher;

import static org.junit.Assert.*;
import java.io.ByteArrayInputStream;
import java.io.EOFException;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.junit.Test;

public class LwebRoomFrameCodecTest {
    @Test public void roundTripsUnicodeAndNewlineFraming() throws Exception {
        byte[] frame = LwebRoomFrameCodec.encode("hello π 🌐");
        assertEquals('\\n', frame[frame.length - 1]);
        byte[] payload = LwebRoomFrameCodec.readFrame(new ByteArrayInputStream(frame));
        assertEquals("hello π 🌐", LwebRoomFrameCodec.decode(payload));
    }

    @Test public void acceptsExactMaximumFrame() throws Exception {
        String message = repeat('x', LwebRoomFrameCodec.MAX_FRAME_BYTES);
        assertEquals(LwebRoomFrameCodec.MAX_FRAME_BYTES + 1, LwebRoomFrameCodec.encode(message).length);
    }

    @Test public void rejectsOversizedOutgoingFrame() {
        assertThrows(IllegalArgumentException.class,
                () -> LwebRoomFrameCodec.encode(repeat('x', LwebRoomFrameCodec.MAX_FRAME_BYTES + 1)));
    }

    @Test public void rejectsNewlineCarriageReturnAndOtherControlCharacters() {
        assertThrows(IllegalArgumentException.class, () -> LwebRoomFrameCodec.encode("one\\ntwo"));
        assertThrows(IllegalArgumentException.class, () -> LwebRoomFrameCodec.encode("one\\rtwo"));
        assertThrows(IllegalArgumentException.class, () -> LwebRoomFrameCodec.encode("one" + String.valueOf((char) 0) + "two"));
    }

    @Test public void rejectsOversizedIncomingFrame() {
        byte[] payload = new byte[LwebRoomFrameCodec.MAX_FRAME_BYTES + 1];
        try {
            LwebRoomFrameCodec.readFrame(new ByteArrayInputStream(payload));
            fail("expected frame limit rejection");
        } catch (IOException expected) { assertTrue(expected.getMessage().contains("4096")); }
    }

    @Test public void rejectsTruncatedFrame() {
        try {
            LwebRoomFrameCodec.readFrame(new ByteArrayInputStream("partial".getBytes(StandardCharsets.UTF_8)));
            fail("expected EOF rejection");
        } catch (EOFException expected) { assertTrue(expected.getMessage().contains("truncated")); }
        catch (IOException unexpected) { fail(unexpected.getMessage()); }
    }

    @Test public void rejectsMalformedUtf8AndEmptyFrames() {
        assertThrows(IOException.class, () -> LwebRoomFrameCodec.decode(new byte[] {(byte) 0xc3, 0x28}));
        assertThrows(IOException.class, () -> LwebRoomFrameCodec.decode(new byte[0]));
    }

    private static String repeat(char value, int count) {
        StringBuilder result = new StringBuilder(count);
        for (int i = 0; i < count; i++) result.append(value);
        return result.toString();
    }
}
""", encoding="utf-8")

# Add message callbacks and connection state queries to both Wi-Fi transports.
aware_path = root / "app/src/main/java/org/lweb/launcher/LwebWifiAwareController.java"
aware = aware_path.read_text(encoding="utf-8")
def aware_replace(old: str, new: str, label: str) -> None:
    global aware
    count = aware.count(old)
    if count != 1: raise SystemExit(f"Wi-Fi Aware {label}: expected one match, found {count}")
    aware = aware.replace(old, new, 1)
aware_replace("    public interface Listener { void onStatus(String message); }\n",
              "    public interface Listener { void onStatus(String message); default void onMessage(String message) {} }\n", "listener")
aware_replace('            @Override public void onMessage(String message) { status("AWARE ROOM MESSAGE: " + message); }\n',
              '            @Override public void onMessage(String message) { if (listener != null) listener.onMessage(message); }\n', "message callback")
aware_replace("""    public void sendRoomMessage(String message) {
        if (roomSocket == null) { status("Wi-Fi Aware room socket is not started"); return; }
        roomSocket.send(message);
    }
""",
"""    public boolean sendRoomMessage(String message) {
        if (roomSocket == null) { status("Wi-Fi Aware room socket is not started"); return false; }
        return roomSocket.send(message);
    }
    public boolean isRoomSocketConnected() { return roomSocket != null && roomSocket.isConnected(); }
""", "send result")
aware_replace("        if (roomSocket != null) roomSocket.close();\n",
              "        if (roomSocket != null) { roomSocket.close(); roomSocket = null; }\n", "socket cleanup")
aware_path.write_text(aware, encoding="utf-8")

direct_path = root / "app/src/main/java/org/lweb/launcher/LwebWifiDirectController.java"
direct = direct_path.read_text(encoding="utf-8")
def direct_replace(old: str, new: str, label: str) -> None:
    global direct
    count = direct.count(old)
    if count != 1: raise SystemExit(f"Wi-Fi Direct {label}: expected one match, found {count}")
    direct = direct.replace(old, new, 1)
direct_replace("    public interface Listener { void onStatus(String message); }\n",
               "    public interface Listener { void onStatus(String message); default void onMessage(String message) {} }\n", "listener")
direct_replace('                @Override public void onMessage(String message) { status("ROOM MESSAGE: " + message); }\n',
               '                @Override public void onMessage(String message) { if (listener != null) listener.onMessage(message); }\n', "message callback")
direct_replace("""    public void sendRoomMessage(String message) {
        if (roomSocket == null) { status("Wi-Fi Direct room socket is not started"); return; }
        roomSocket.send(message);
    }
""",
"""    public boolean sendRoomMessage(String message) {
        if (roomSocket == null) { status("Wi-Fi Direct room socket is not started"); return false; }
        return roomSocket.send(message);
    }
    public boolean isRoomSocketConnected() { return roomSocket != null && roomSocket.isConnected(); }
""", "send result")
direct_path.write_text(direct, encoding="utf-8")

# Update Session chat to show actual received messages and only clear after a successful send.
main = main_path.read_text(encoding="utf-8")
def main_replace_chat(old: str, new: str, label: str) -> None:
    global main
    count = main.count(old)
    if count != 1: raise SystemExit(f"Session chat {label}: expected one match, found {count}")
    main = main.replace(old, new, 1)
main_replace_chat("    private LinearLayout authenticatedPeerList;\n",
                  "    private LinearLayout authenticatedPeerList;\n    private TextView chatView;\n", "chat view state")
main_replace_chat(
    '        TextView chat = label("ROOM CHAT\\n\\nNo messages yet. Messages from the active room transport appear here.", 15, MUTED); chat.setGravity(Gravity.TOP); chat.setPadding(16, 18, 16, 18); chat.setBackground(card(PANEL)); page.addView(chat, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 330));',
    '        chatView = label("ROOM CHAT\\n\\nNo messages yet. Room socket messages are currently plaintext and unauthenticated.", 15, MUTED); chatView.setGravity(Gravity.TOP); chatView.setPadding(16, 18, 16, 18); chatView.setBackground(card(PANEL)); page.addView(chatView, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 330));',
    "chat panel",
)
main_replace_chat(
    '        Button send = button("SEND", ACCENT); send.setOnClickListener(v -> { String text = message.getText().toString().trim(); if (text.isEmpty()) return; if (wifiAware != null) wifiAware.sendRoomMessage(text); else if (wifi != null) wifi.sendRoomMessage(text); else { append("Start Wi-Fi Aware publish/subscribe or Wi-Fi Direct room socket from Manager first."); return; } append("ME: " + text); message.setText(""); }); composer.addView(send, new LinearLayout.LayoutParams(120, 64)); page.addView(composer);',
    '        Button send = button("SEND", ACCENT); send.setOnClickListener(v -> { String text = message.getText().toString().trim(); if (text.isEmpty()) return; boolean sent = false; if (wifiAware != null && wifiAware.isRoomSocketConnected()) sent = wifiAware.sendRoomMessage(text); else if (wifi != null && wifi.isRoomSocketConnected()) sent = wifi.sendRoomMessage(text); if (!sent) { append("Message not sent: no connected room socket or the frame was rejected."); return; } appendChatMessage("ME: " + text); message.setText(""); }); composer.addView(send, new LinearLayout.LayoutParams(120, 64)); page.addView(composer);',
    "send only on connected transport",
)
main_replace_chat(
    '        TextView lock = label("ROOM CHAT  ·  choose Aware or Direct in Manager, then send here", 12, MUTED);',
    '        TextView lock = label("EXPERIMENTAL TRANSPORT  ·  plaintext, no end-to-end authentication or encryption", 12, MUTED);',
    "transport warning",
)
main_replace_chat(
    "    private void refreshRoomStatus() { if (roomStatus != null) roomStatus.setText(roomSummary()); }\n",
    "    private void refreshRoomStatus() { if (roomStatus != null) roomStatus.setText(roomSummary()); }\n"
    "    private void appendChatMessage(String message) {\n"
    "        runOnUiThread(() -> {\n"
    "            if (chatView == null) return;\n"
    "            String current = chatView.getText().toString();\n"
    "            if (current.length() > 12000) current = current.substring(current.length() - 9000);\n"
    "            chatView.setText(current + \"\\n\\n\" + message);\n"
    "        });\n"
    "    }\n",
    "chat message rendering",
)
old_wifi_listener = 'wifi.setListener(this::append);'
new_wifi_listener = 'wifi.setListener(new LwebWifiDirectController.Listener() { @Override public void onStatus(String m) { runOnUiThread(() -> append(m)); } @Override public void onMessage(String m) { appendChatMessage("PEER: " + m); } });'
if main.count(old_wifi_listener) != 2: raise SystemExit("expected two Wi-Fi Direct listener registrations")
main = main.replace(old_wifi_listener, new_wifi_listener)
main_replace_chat('wifiAware.setListener(this::append);',
    'wifiAware.setListener(new LwebWifiAwareController.Listener() { @Override public void onStatus(String m) { runOnUiThread(() -> append(m)); } @Override public void onMessage(String m) { appendChatMessage("PEER: " + m); } });',
    "Wi-Fi Aware listener")
main_path.write_text(main, encoding="utf-8")

# Correct the safety description: only the BLE encounter is signed; room text is not.
main = main_path.read_text(encoding="utf-8")
old_safety = "Mandatory v0 DATA is signed, not encrypted. Do not send passwords, private keys, health, financial, or other sensitive information."
new_safety = "BLE peer encounters use Ed25519 signatures. Current Wi-Fi room messages are plaintext and do not authenticate message senders or provide end-to-end encryption. Do not send passwords, private keys, health, financial, or other sensitive information."
if main.count(old_safety) != 1: raise SystemExit("DATA SAFETY description not found exactly once")
main_path.write_text(main.replace(old_safety, new_safety, 1), encoding="utf-8")

print("Added bounded UTF-8 room frames, surfaced received messages in Session, and corrected transport safety claims.")


# Ensure Wi-Fi Direct sockets are closed with the Activity lifecycle.
direct = direct_path.read_text(encoding="utf-8")
needle = "    private String formatRecord(String name, Map<String, String> record) {"
if direct.count(needle) != 1: raise SystemExit("Wi-Fi Direct formatRecord insertion point missing")
direct = direct.replace(needle,
    "    public void close() { if (roomSocket != null) { roomSocket.close(); roomSocket = null; } }\n\n" + needle, 1)
direct_path.write_text(direct, encoding="utf-8")

main = main_path.read_text(encoding="utf-8")
old_destroy = "@Override protected void onDestroy() { if (ble != null) ble.close(); if (wifiAware != null) wifiAware.close(); super.onDestroy(); }"
new_destroy = "@Override protected void onDestroy() { if (ble != null) ble.close(); if (wifiAware != null) wifiAware.close(); if (wifi != null) wifi.close(); super.onDestroy(); }"
if main.count(old_destroy) != 1: raise SystemExit("MainActivity onDestroy block not found exactly once")
main_path.write_text(main.replace(old_destroy, new_destroy, 1), encoding="utf-8")



# Keep a peer visible until every authenticated GATT session for its address ends.
ble_source = ble_path.read_text(encoding="utf-8")
def ble_replace_sessions(old: str, new: str, label: str) -> None:
    global ble_source
    count = ble_source.count(old)
    if count != 1: raise SystemExit(f"BLE session tracking {label}: expected one match, found {count}")
    ble_source = ble_source.replace(old, new, 1)

ble_replace_sessions(
    "import java.util.HashSet;\nimport java.util.Set;\n",
    "import java.util.HashSet;\nimport java.util.HashMap;\nimport java.util.IdentityHashMap;\nimport java.util.Map;\nimport java.util.Set;\n",
    "session map imports",
)
ble_replace_sessions(
    "    private final Set<String> authenticatedAddresses = Collections.newSetFromMap(new ConcurrentHashMap<>());\n",
    "    private final Map<String, Set<LwebHandshake>> authenticatedSessionsByAddress = new HashMap<>();\n",
    "authenticated session map",
)
ble_replace_sessions(
    "    @SuppressLint(\"MissingPermission\") private void peerAuthenticated(BluetoothDevice device, LwebHandshake session) {\n"
    "        if (session == null || listener == null) return;\n"
    "        byte[] peerId = session.getPeerNodeId(), peerKey = session.getPeerPublicKey();\n"
    "        if (peerId == null || peerKey == null) return;\n"
    "        String address = device.getAddress();\n"
    "        if (authenticatedAddresses.add(address)) listener.onPeerAuthenticated(nodeIdText(peerId), peerKey, address);\n"
    "    }\n",
    "    @SuppressLint(\"MissingPermission\") private synchronized void peerAuthenticated(BluetoothDevice device, LwebHandshake session) {\n"
    "        if (session == null || listener == null) return;\n"
    "        byte[] peerId = session.getPeerNodeId(), peerKey = session.getPeerPublicKey();\n"
    "        if (peerId == null || peerKey == null) return;\n"
    "        String address = device.getAddress();\n"
    "        Set<LwebHandshake> sessions = authenticatedSessionsByAddress.get(address);\n"
    "        if (sessions == null) { sessions = Collections.newSetFromMap(new IdentityHashMap<>()); authenticatedSessionsByAddress.put(address, sessions); }\n"
    "        boolean firstSession = sessions.isEmpty();\n"
    "        if (!sessions.add(session)) return;\n"
    "        if (firstSession) listener.onPeerAuthenticated(nodeIdText(peerId), peerKey, address);\n"
    "    }\n"
    "    @SuppressLint(\"MissingPermission\") private synchronized void peerDisconnected(BluetoothDevice device, LwebHandshake session) {\n"
    "        if (session == null) return;\n"
    "        String address = device.getAddress();\n"
    "        Set<LwebHandshake> sessions = authenticatedSessionsByAddress.get(address);\n"
    "        if (sessions == null || !sessions.remove(session)) return;\n"
    "        if (sessions.isEmpty()) { authenticatedSessionsByAddress.remove(address); if (listener != null) listener.onPeerDisconnected(address); }\n"
    "    }\n",
    "session reference counting",
)
ble_replace_sessions(
    "                    if (serverPeer != null && serverPeer.getAddress().equals(device.getAddress())) { serverPeer = null; peripheralHandshake = null; }\n"
    "                    if (authenticatedAddresses.remove(device.getAddress()) && listener != null) listener.onPeerDisconnected(device.getAddress());\n",
    "                    LwebHandshake endedSession = null;\n"
    "                    if (serverPeer != null && serverPeer.getAddress().equals(device.getAddress())) { endedSession = peripheralHandshake; serverPeer = null; peripheralHandshake = null; }\n"
    "                    peerDisconnected(device, endedSession);\n",
    "peripheral session decrement",
)
ble_replace_sessions(
    "                    if (authenticatedAddresses.remove(g.getDevice().getAddress()) && listener != null) listener.onPeerDisconnected(g.getDevice().getAddress());\n"
    "                    if (gatt == g) { gatt = null; centralHandshake = null; }\n",
    "                    LwebHandshake endedSession = gatt == g ? centralHandshake : null;\n"
    "                    if (gatt == g) { gatt = null; centralHandshake = null; }\n"
    "                    peerDisconnected(g.getDevice(), endedSession);\n",
    "central session decrement",
)
ble_replace_sessions(
    "        if (listener != null) for (String address : new HashSet<>(authenticatedAddresses)) listener.onPeerDisconnected(address);\n"
    "        authenticatedAddresses.clear(); subscribedPeers.clear(); serverPeer = null; peripheralHandshake = null; centralHandshake = null;\n",
    "        if (listener != null) for (String address : new HashSet<>(authenticatedSessionsByAddress.keySet())) listener.onPeerDisconnected(address);\n"
    "        authenticatedSessionsByAddress.clear(); subscribedPeers.clear(); serverPeer = null; peripheralHandshake = null; centralHandshake = null;\n",
    "session cleanup",
)
# This controller intentionally supports one outgoing GATT connection at a time.
ble_replace_sessions(
    "    private void connect(BluetoothDevice device) {\n        centralHandshake = new LwebHandshake(context);\n",
    "    private void connect(BluetoothDevice device) {\n"
    "        if (gatt != null) { status(\"GATT central connection already active; disconnect before selecting another peer\"); return; }\n"
    "        centralHandshake = new LwebHandshake(context);\n",
    "single central connection guard",
)
ble_path.write_text(ble_source, encoding="utf-8")



# Wait for Android's asynchronous GATT service-added callback before advertising,
# and own/stop the advertiser as part of the controller lifecycle.
ble_source = ble_path.read_text(encoding="utf-8")
def ble_replace_gatt_lifecycle(old: str, new: str, label: str) -> None:
    global ble_source
    count = ble_source.count(old)
    if count != 1: raise SystemExit(f"BLE GATT lifecycle {label}: expected one match, found {count}")
    ble_source = ble_source.replace(old, new, 1)

ble_replace_gatt_lifecycle(
    "    private BluetoothGattServer gattServer;\n",
    "    private BluetoothGattServer gattServer;\n"
    "    private BluetoothLeAdvertiser advertiser;\n"
    "    private AdvertiseCallback advertiseCallback;\n"
    "    private AdvertiseData advertiseData;\n"
    "    private AdvertiseSettings advertiseSettings;\n",
    "advertiser state",
)
ble_replace_gatt_lifecycle(
    "    public void startPeripheral() {\n        if (adapter == null || !adapter.isEnabled())",
    "    public void startPeripheral() {\n        if (gattServer != null || advertiser != null) { status(\"BLE peripheral is already running\"); return; }\n"
    "        if (adapter == null || !adapter.isEnabled())",
    "prevent duplicate peripheral startup",
)
ble_replace_gatt_lifecycle(
    "        BluetoothLeAdvertiser advertiser = adapter.getBluetoothLeAdvertiser();\n",
    "        advertiser = adapter.getBluetoothLeAdvertiser();\n",
    "retain advertiser instance",
)
ble_replace_gatt_lifecycle(
    "        gattServer = manager.openGattServer(context, new BluetoothGattServerCallback() {\n",
    "        gattServer = manager.openGattServer(context, new BluetoothGattServerCallback() {\n"
    "            @Override public void onServiceAdded(int statusCode, BluetoothGattService service) {\n"
    "                if (!SERVICE_UUID.equals(service.getUuid())) return;\n"
    "                if (statusCode == BluetoothGatt.GATT_SUCCESS) startAdvertising();\n"
    "                else { status(\"BLE GATT service registration failed: \" + statusCode); stopPeripheral(); }\n"
    "            }\n",
    "wait for service registration",
)
old_advertise = """        if (gattServer == null || !gattServer.addService(service)) { status("BLE state: could not open the Lweb GATT service"); return; }
        AdvertiseData data = new AdvertiseData.Builder().addServiceUuid(new ParcelUuid(SERVICE_UUID)).setIncludeDeviceName(false).build();
        AdvertiserCallback callback = new AdvertiserCallback();
        advertiser.startAdvertising(new AdvertiseSettings.Builder().setAdvertiseMode(AdvertiseSettings.ADVERTISE_MODE_LOW_LATENCY).setConnectable(true).setTxPowerLevel(AdvertiseSettings.ADVERTISE_TX_POWER_HIGH).build(), data, callback);"""
new_advertise = """        advertiseData = new AdvertiseData.Builder().addServiceUuid(new ParcelUuid(SERVICE_UUID)).setIncludeDeviceName(false).build();
        advertiseSettings = new AdvertiseSettings.Builder().setAdvertiseMode(AdvertiseSettings.ADVERTISE_MODE_LOW_LATENCY)
                .setConnectable(true).setTxPowerLevel(AdvertiseSettings.ADVERTISE_TX_POWER_HIGH).build();
        if (gattServer == null || !gattServer.addService(service)) {
            status("BLE state: could not register the Lweb GATT service");
            stopPeripheral();
            return;
        }"""
ble_replace_gatt_lifecycle(old_advertise, new_advertise, "defer advertising until service added")
ble_replace_gatt_lifecycle(
    "    private final class AdvertiserCallback extends AdvertiseCallback {\n",
    "    @SuppressLint(\"MissingPermission\") private void startAdvertising() {\n"
    "        if (advertiser == null || advertiseData == null || advertiseSettings == null || gattServer == null) {\n"
    "            status(\"BLE advertising skipped: peripheral resources are not ready\"); return;\n"
    "        }\n"
    "        advertiseCallback = new AdvertiserCallback();\n"
    "        try { advertiser.startAdvertising(advertiseSettings, advertiseData, advertiseCallback); }\n"
    "        catch (RuntimeException error) { status(\"BLE advertising failed: \" + error.getMessage()); stopPeripheral(); }\n"
    "    }\n\n"
    "    @SuppressLint(\"MissingPermission\") private void stopPeripheral() {\n"
    "        if (advertiser != null && advertiseCallback != null) {\n"
    "            try { advertiser.stopAdvertising(advertiseCallback); } catch (RuntimeException error) { status(\"BLE stop advertising: \" + error.getMessage()); }\n"
    "        }\n"
    "        advertiseCallback = null; advertiser = null; advertiseData = null; advertiseSettings = null;\n"
    "        if (gattServer != null) { gattServer.close(); gattServer = null; }\n"
    "        serverPeer = null; peripheralHandshake = null; subscribedPeers.clear();\n"
    "    }\n\n"
    "    private final class AdvertiserCallback extends AdvertiseCallback {\n",
    "advertiser lifecycle helpers",
)
ble_replace_gatt_lifecycle(
    "        @Override public void onStartFailure(int errorCode) { status(\"BLE state: advertising failed: \" + errorCode); }\n",
    "        @Override public void onStartFailure(int errorCode) { status(\"BLE state: advertising failed: \" + errorCode); stopPeripheral(); }\n",
    "stop after advertising failure",
)
ble_replace_gatt_lifecycle(
    "        if (gattServer != null) { gattServer.close(); gattServer = null; }\n"
    "        if (listener != null) for (String address : new HashSet<>(authenticatedSessionsByAddress.keySet())) listener.onPeerDisconnected(address);\n",
    "        stopPeripheral();\n"
    "        if (listener != null) for (String address : new HashSet<>(authenticatedSessionsByAddress.keySet())) listener.onPeerDisconnected(address);\n",
    "close peripheral resources",
)
ble_replace_gatt_lifecycle(
    "    @SuppressLint(\"MissingPermission\") public void close() {\n",
    "    @SuppressLint(\"MissingPermission\") public synchronized void close() {\n",
    "serialize close against peer callbacks",
)
ble_path.write_text(ble_source, encoding="utf-8")



# Fail closed on GATT setup and malformed writes; do not leave a target scan hanging.
ble_source = ble_path.read_text(encoding="utf-8")
def ble_replace_failclosed(old: str, new: str, label: str) -> None:
    global ble_source
    count = ble_source.count(old)
    if count != 1: raise SystemExit(f"BLE failure handling {label}: expected one match, found {count}")
    ble_source = ble_source.replace(old, new, 1)

ble_replace_failclosed(
    "                if (responseNeeded) gattServer.sendResponse(device, requestId, BluetoothGatt.GATT_SUCCESS, 0, null);\n"
    "                if (!CONTROL_UUID.equals(characteristic.getUuid()) || value == null || value.length == 0) return;\n",
    "                if (preparedWrite || offset != 0 || characteristic == null || !CONTROL_UUID.equals(characteristic.getUuid())\n"
    "                        || value == null || value.length == 0 || value.length > 512) {\n"
    "                    if (responseNeeded) gattServer.sendResponse(device, requestId, BluetoothGatt.GATT_REQUEST_NOT_SUPPORTED, 0, null);\n"
    "                    return;\n"
    "                }\n"
    "                if (responseNeeded) gattServer.sendResponse(device, requestId, BluetoothGatt.GATT_SUCCESS, 0, null);\n",
    "validate peripheral characteristic writes",
)
ble_replace_failclosed(
    "                    }\n"
    "                } catch (RuntimeException error) { status(\"Lweb peripheralHandshake rejected: \" + error.getMessage()); }\n",
    "                    } else {\n"
    "                        status(\"Lweb peripheralHandshake rejected an unknown message type\");\n"
    "                        gattServer.cancelConnection(device);\n"
    "                    }\n"
    "                } catch (RuntimeException error) {\n"
    "                    status(\"Lweb peripheralHandshake rejected: \" + error.getMessage());\n"
    "                    if (gattServer != null) gattServer.cancelConnection(device);\n"
    "                }\n",
    "close malformed peripheral handshake",
)
ble_replace_failclosed(
    '                if (statusCode != BluetoothGatt.GATT_SUCCESS) { status("GATT state: service discovery failed " + statusCode); return; }\n',
    '                if (statusCode != BluetoothGatt.GATT_SUCCESS) { status("GATT state: service discovery failed " + statusCode); g.disconnect(); return; }\n',
    "service discovery failure",
)
ble_replace_failclosed(
    '                if (characteristic == null) { status("GATT state: Lweb control characteristic missing"); return; }\n',
    '                if (characteristic == null) { status("GATT state: Lweb control characteristic missing"); g.disconnect(); return; }\n',
    "missing control characteristic",
)
ble_replace_failclosed(
    "                g.setCharacteristicNotification(characteristic, true);\n",
    '                if (!g.setCharacteristicNotification(characteristic, true)) { status("GATT state: could not enable notifications"); g.disconnect(); return; }\n',
    "notification enable failure",
)
ble_replace_failclosed(
    '                if (descriptor == null) { status("GATT state: notification descriptor missing"); return; }\n',
    '                if (descriptor == null) { status("GATT state: notification descriptor missing"); g.disconnect(); return; }\n',
    "missing CCCD",
)
ble_replace_failclosed(
    "                descriptor.setValue(BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE);\n"
    "                g.writeDescriptor(descriptor);\n",
    '                descriptor.setValue(BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE);\n'
    '                if (!g.writeDescriptor(descriptor)) { status("GATT state: CCCD write could not be queued"); g.disconnect(); }\n',
    "CCCD queue failure",
)
ble_replace_failclosed(
    "                if (CCCD_UUID.equals(descriptor.getUuid()) && statusCode == BluetoothGatt.GATT_SUCCESS) {\n"
    "                    status(\"Lweb centralHandshake: notifications ready; sending HELLO\"); write(g, g.getService(SERVICE_UUID).getCharacteristic(CONTROL_UUID), centralHandshake.hello());\n"
    "                }\n",
    "                if (CCCD_UUID.equals(descriptor.getUuid())) {\n"
    "                    if (statusCode == BluetoothGatt.GATT_SUCCESS) {\n"
    "                        status(\"Lweb centralHandshake: notifications ready; sending HELLO\");\n"
    "                        write(g, g.getService(SERVICE_UUID).getCharacteristic(CONTROL_UUID), centralHandshake.hello());\n"
    "                    } else { status(\"GATT state: CCCD write failed \" + statusCode); g.disconnect(); }\n"
    "                }\n",
    "CCCD completion failure",
)
ble_replace_failclosed(
    "        } catch (RuntimeException error) { status(\"Lweb centralHandshake failed: \" + error.getMessage()); }\n",
    "        } catch (RuntimeException error) { status(\"Lweb centralHandshake failed: \" + error.getMessage()); g.disconnect(); }\n",
    "close malformed central handshake",
)
ble_path.write_text(ble_source, encoding="utf-8")



# Use overflow-safe freshness windows for peer-supplied signed timestamps.
handshake = handshake_path.read_text(encoding="utf-8")
def hs_replace_time(old: str, new: str, label: str) -> None:
    global handshake
    count = handshake.count(old)
    if count != 1: raise SystemExit(f"handshake time validation {label}: expected one match, found {count}")
    handshake = handshake.replace(old, new, 1)

hs_replace_time(
    "    private long challengeExpiryMillis;\n",
    "    private long challengeExpiryMillis;\n    private long challengeIssuedAtMillis;\n",
    "issued-at state",
)
hs_replace_time(
    "        if (lifetime < 1 || lifetime > 120 || issuedAt > now + 30000L || now - issuedAt > lifetime * 1000L + 30000L) throw new IllegalArgumentException(\"HELLO timestamp invalid\");\n",
    "        if (!isHelloTimeValid(issuedAt, lifetime, now)) throw new IllegalArgumentException(\"HELLO timestamp invalid\");\n",
    "HELLO freshness",
)
hs_replace_time(
    "        challengeExpiryMillis = Math.addExact(now, 30_000L);\n",
    "        challengeIssuedAtMillis = now;\n        challengeExpiryMillis = Math.addExact(now, 30_000L);\n",
    "challenge issue time",
)
hs_replace_time(
    "        if (issuedAt > now + 30_000L || expiresAt <= now || expiresAt <= issuedAt || expiresAt - issuedAt > 60_000L)\n"
    "            throw new IllegalArgumentException(\"challenge expired or timestamp invalid\");\n",
    "        if (!isChallengeTimeValid(issuedAt, expiresAt, now))\n"
    "            throw new IllegalArgumentException(\"challenge expired or timestamp invalid\");\n",
    "challenge freshness",
)
hs_replace_time(
    "            if (expiresAt != challengeExpiryMillis || now > expiresAt || responseTime > now + 30_000L || responseTime > expiresAt) return false;\n",
    "            if (expiresAt != challengeExpiryMillis || now > expiresAt || responseTime < challengeIssuedAtMillis - 30_000L\n"
    "                    || responseTime > now + 30_000L || responseTime > expiresAt) return false;\n",
    "response freshness",
)
hs_replace_time(
    "            verifierNonce = null; challengeTranscript = null; challengePath = null; challengeExpiryMillis = 0;\n",
    "            verifierNonce = null; challengeTranscript = null; challengePath = null; challengeExpiryMillis = 0; challengeIssuedAtMillis = 0;\n",
    "clear freshness state",
)
needle = "    public static byte[] nodeIdFromMessage(byte[] message) {\n"
if handshake.count(needle) != 1: raise SystemExit("handshake timestamp helper insertion point missing")
helpers = """    static boolean isHelloTimeValid(long issuedAt, int lifetimeSeconds, long now) {
        if (lifetimeSeconds < 1 || lifetimeSeconds > 120) return false;
        long allowedAge = lifetimeSeconds * 1000L + 30_000L;
        long oldest = now < Long.MIN_VALUE + allowedAge ? Long.MIN_VALUE : now - allowedAge;
        long newest = now > Long.MAX_VALUE - 30_000L ? Long.MAX_VALUE : now + 30_000L;
        return issuedAt >= oldest && issuedAt <= newest;
    }

    static boolean isChallengeTimeValid(long issuedAt, long expiresAt, long now) {
        long oldest = now < Long.MIN_VALUE + 90_000L ? Long.MIN_VALUE : now - 90_000L;
        long newest = now > Long.MAX_VALUE - 30_000L ? Long.MAX_VALUE : now + 30_000L;
        long latestExpiry = issuedAt > Long.MAX_VALUE - 60_000L ? Long.MAX_VALUE : issuedAt + 60_000L;
        return issuedAt >= oldest && issuedAt <= newest && expiresAt > now
                && expiresAt > issuedAt && expiresAt <= latestExpiry;
    }

"""
handshake = handshake.replace(needle, helpers + needle, 1)
handshake_path.write_text(handshake, encoding="utf-8")

handshake_test = root / "app/src/test/java/org/lweb/launcher/LwebHandshakeTest.java"
test_source = handshake_test.read_text(encoding="utf-8")
needle_test = "    @Test public void malformedPathsAreRejected() {\n"
if test_source.count(needle_test) != 1: raise SystemExit("handshake test insertion point missing")
tests = """    @Test public void rejectsOverflowingAndStaleSignedTimestamps() {
        long now = 1_700_000_000_000L;
        assertFalse(LwebHandshake.isChallengeTimeValid(Long.MIN_VALUE, Long.MAX_VALUE, now));
        assertFalse(LwebHandshake.isChallengeTimeValid(now - 120_000L, Long.MAX_VALUE, now));
        assertFalse(LwebHandshake.isChallengeTimeValid(now - 120_000L, now + 30_000L, now));
        assertTrue(LwebHandshake.isChallengeTimeValid(now, now + 30_000L, now));
        assertFalse(LwebHandshake.isHelloTimeValid(Long.MIN_VALUE, 30, now));
        assertTrue(LwebHandshake.isHelloTimeValid(now, 30, now));
    }

"""
test_source = test_source.replace(needle_test, tests + needle_test, 1)
handshake_test.write_text(test_source, encoding="utf-8")



# Retain and unregister the Wi-Fi Aware NetworkCallback instead of leaking a request.
aware = aware_path.read_text(encoding="utf-8")
def aware_replace_lifecycle(old: str, new: str, label: str) -> None:
    global aware
    count = aware.count(old)
    if count != 1: raise SystemExit(f"Wi-Fi Aware lifecycle {label}: expected one match, found {count}")
    aware = aware.replace(old, new, 1)

aware_replace_lifecycle(
    "    private Network network;\n",
    "    private Network network;\n    private ConnectivityManager.NetworkCallback networkCallback;\n",
    "network callback state",
)
aware_replace_lifecycle(
    "        NetworkRequest request = new NetworkRequest.Builder()\n"
    "                .addTransportType(NetworkCapabilities.TRANSPORT_WIFI_AWARE)\n"
    "                .setNetworkSpecifier(specifier).build();\n"
    "        connectivity.requestNetwork(request, new ConnectivityManager.NetworkCallback() {\n",
    "        if (connectivity == null) { status(\"Wi-Fi Aware connectivity service unavailable\"); return; }\n"
    "        if (networkCallback != null) { status(\"Wi-Fi Aware network request is already active\"); return; }\n"
    "        NetworkRequest request = new NetworkRequest.Builder()\n"
    "                .addTransportType(NetworkCapabilities.TRANSPORT_WIFI_AWARE)\n"
    "                .setNetworkSpecifier(specifier).build();\n"
    "        networkCallback = new ConnectivityManager.NetworkCallback() {\n",
    "retain callback",
)
aware_replace_lifecycle(
    '            @Override public void onUnavailable() { status("Wi-Fi Aware data path unavailable"); }\n'
    '        }, handler);\n',
    '            @Override public void onUnavailable() { network = null; networkCallback = null; status("Wi-Fi Aware data path unavailable"); }\n'
    '        };\n'
    '        try { connectivity.requestNetwork(request, networkCallback, handler); }\n'
    '        catch (RuntimeException error) { networkCallback = null; status("Wi-Fi Aware network request failed: " + error.getMessage()); }\n',
    "request callback registration",
)
aware_replace_lifecycle(
    '        if (network != null && connectivity != null) { /* callback is released with process/session teardown */ }\n',
    '        if (networkCallback != null && connectivity != null) {\n'
    '            try { connectivity.unregisterNetworkCallback(networkCallback); }\n'
    '            catch (IllegalArgumentException error) { status("Wi-Fi Aware callback already unregistered"); }\n'
    '            networkCallback = null;\n'
    '        }\n',
    "unregister network callback",
)
aware_path.write_text(aware, encoding="utf-8")

# Keep product-facing protocol status text independent from internal variable names.
ble_source = ble_path.read_text(encoding="utf-8")
ble_source = ble_source.replace("Lweb peripheralHandshake", "Lweb handshake")
ble_source = ble_source.replace("Lweb centralHandshake", "Lweb handshake")
ble_path.write_text(ble_source, encoding="utf-8")



# Guard Android service/connection acquisition failures and avoid scanning into a busy GATT slot.
ble_source = ble_path.read_text(encoding="utf-8")
def ble_replace_platform(old: str, new: str, label: str) -> None:
    global ble_source
    count = ble_source.count(old)
    if count != 1: raise SystemExit(f"BLE platform guard {label}: expected one match, found {count}")
    ble_source = ble_source.replace(old, new, 1)

ble_replace_platform(
    "        BluetoothManager manager = (BluetoothManager) context.getSystemService(Context.BLUETOOTH_SERVICE);\n"
    "        gattServer = manager.openGattServer(context, new BluetoothGattServerCallback() {\n",
    "        BluetoothManager manager = (BluetoothManager) context.getSystemService(Context.BLUETOOTH_SERVICE);\n"
    "        if (manager == null) { status(\"BLE state: Bluetooth manager unavailable\"); stopPeripheral(); return; }\n"
    "        gattServer = manager.openGattServer(context, new BluetoothGattServerCallback() {\n",
    "BluetoothManager availability",
)
ble_replace_platform(
    "    public void scanAndConnect(final String targetNodeId) {\n",
    "    public void scanAndConnect(final String targetNodeId) {\n"
    "        if (gatt != null) { status(\"BLE state: disconnect the current central peer before scanning for another target\"); return; }\n",
    "avoid scanning with occupied central slot",
)
ble_replace_platform(
    "    public void connectDevice(BluetoothDevice device) {\n",
    "    public void connectDevice(BluetoothDevice device) {\n"
    "        if (gatt != null) { status(\"GATT central connection already active; disconnect before selecting another peer\"); return; }\n"
    "        if (device == null) { status(\"GATT central connection rejected: device is null\"); return; }\n",
    "manual connection guard",
)
ble_replace_platform(
    "    private void connect(BluetoothDevice device) {\n        if (gatt != null) { status(\"GATT central connection already active; disconnect before selecting another peer\"); return; }\n",
    "    private void connect(BluetoothDevice device) {\n"
    "        if (device == null) { status(\"GATT central connection rejected: device is null\"); return; }\n"
    "        if (gatt != null) { status(\"GATT central connection already active; disconnect before selecting another peer\"); return; }\n",
    "central device null guard",
)
ble_replace_platform(
    "        }, BluetoothDevice.TRANSPORT_LE);\n    }\n\n    private static String nodeIdText",
    "        }, BluetoothDevice.TRANSPORT_LE);\n"
    "        if (gatt == null) {\n"
    "            centralHandshake = null;\n"
    "            status(\"GATT central connection could not be started by Android\");\n"
    "            if (expectedTargetNodeId != null && !expectedTargetMatched) startTargetScan();\n"
    "        }\n"
    "    }\n\n    private static String nodeIdText",
    "connectGatt null result",
)
ble_path.write_text(ble_source, encoding="utf-8")


# Make the listening socket visible to close() before bind/accept can block.
# This closes a shutdown race where close() could run after bind() but before
# the ServerSocket was published, leaving the worker blocked indefinitely.
room_socket_path = root / "app/src/main/java/org/lweb/launcher/LwebRoomSocket.java"
room_socket = room_socket_path.read_text(encoding="utf-8")
def room_socket_replace(old: str, new: str, label: str) -> None:
    global room_socket
    count = room_socket.count(old)
    if count != 1:
        raise SystemExit(f"room socket {label}: expected exactly one match, found {count}")
    room_socket = room_socket.replace(old, new, 1)

room_socket_replace(
    "    private final Listener listener;\n",
    "    interface ServerSocketFactory { ServerSocket create() throws IOException; }\n\n"
    "    private final Listener listener;\n"
    "    private final ServerSocketFactory serverSocketFactory;\n",
    "injectable server socket factory",
)
room_socket_replace(
    "    public LwebRoomSocket(Listener listener) { this.listener = listener; }\n",
    "    public LwebRoomSocket(Listener listener) { this(listener, ServerSocket::new); }\n\n"
    "    LwebRoomSocket(Listener listener, ServerSocketFactory serverSocketFactory) {\n"
    "        if (serverSocketFactory == null) throw new IllegalArgumentException(\"server socket factory is required\");\n"
    "        this.listener = listener;\n"
    "        this.serverSocketFactory = serverSocketFactory;\n"
    "    }\n",
    "constructor",
)
room_socket_replace(
    "        io.execute(() -> {\n"
    "            try (ServerSocket listening = new ServerSocket()) {\n"
    "                listening.setReuseAddress(true);\n"
    "                listening.bind(new InetSocketAddress(port));\n"
    "                server = listening;\n"
    "                status(\"ROOM SOCKET LISTENING on port \" + port);\n"
    "                while (running) {\n"
    "                    Socket incoming = listening.accept();\n"
    "                    incoming.setTcpNoDelay(true);\n"
    "                    accept(incoming);\n"
    "                }\n"
    "            } catch (IOException error) {\n"
    "                if (running) status(\"ROOM SOCKET SERVER ERROR: \" + error.getMessage());\n"
    "            } finally {\n"
    "                running = false;\n"
    "                server = null;\n"
    "            }\n"
    "        });\n",
    "        io.execute(() -> {\n"
    "            ServerSocket listening = null;\n"
    "            try {\n"
    "                listening = serverSocketFactory.create();\n"
    "                if (listening == null) throw new IOException(\"server socket factory returned null\");\n"
    "                server = listening;\n"
    "                listening.setReuseAddress(true);\n"
    "                listening.bind(new InetSocketAddress(port));\n"
    "                if (!running) return;\n"
    "                status(\"ROOM SOCKET LISTENING on port \" + port);\n"
    "                while (running) {\n"
    "                    Socket incoming = listening.accept();\n"
    "                    incoming.setTcpNoDelay(true);\n"
    "                    accept(incoming);\n"
    "                }\n"
    "            } catch (IOException error) {\n"
    "                if (running) status(\"ROOM SOCKET SERVER ERROR: \" + error.getMessage());\n"
    "            } finally {\n"
    "                if (server == listening) server = null;\n"
    "                closeQuietly(listening);\n"
    "                running = false;\n"
    "            }\n"
    "        });\n",
    "publish server before blocking bind",
)
room_socket_path.write_text(room_socket, encoding="utf-8")

room_socket_test = root / "app/src/test/java/org/lweb/launcher/LwebRoomSocketTest.java"
room_socket_test.parent.mkdir(parents=True, exist_ok=True)
room_socket_test.write_text("""package org.lweb.launcher;

import org.junit.Test;
import java.io.IOException;
import java.net.ServerSocket;
import java.net.SocketAddress;
import java.net.SocketException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import static org.junit.Assert.*;

public class LwebRoomSocketTest {
    @Test public void closeDuringServerBindClosesPublishedServerSocket() throws Exception {
        CountDownLatch bindEntered = new CountDownLatch(1);
        CountDownLatch releaseBind = new CountDownLatch(1);
        CountDownLatch bindExited = new CountDownLatch(1);
        AtomicBoolean closeCalled = new AtomicBoolean(false);

        ServerSocket blocked = new ServerSocket() {
            @Override public void bind(SocketAddress endpoint) throws IOException {
                bindEntered.countDown();
                try {
                    if (!releaseBind.await(2, TimeUnit.SECONDS)) throw new IOException("test bind timed out");
                    if (isClosed()) throw new SocketException("socket closed during bind");
                    super.bind(endpoint);
                } catch (InterruptedException error) {
                    Thread.currentThread().interrupt();
                    throw new IOException("test bind interrupted", error);
                } finally {
                    bindExited.countDown();
                }
            }

            @Override public void close() throws IOException {
                closeCalled.set(true);
                releaseBind.countDown();
                super.close();
            }
        };

        LwebRoomSocket socket = new LwebRoomSocket(null, () -> blocked);
        socket.startServer(38472);
        try {
            assertTrue("server worker did not enter bind", bindEntered.await(2, TimeUnit.SECONDS));
            socket.close();
            assertTrue("close() did not close the in-progress listening socket", closeCalled.get());
            assertTrue("bind worker did not exit after close", bindExited.await(2, TimeUnit.SECONDS));
        } finally {
            releaseBind.countDown();
            socket.close();
            blocked.close();
        }
    }
}
""", encoding="utf-8")

print("Added deterministic room-socket shutdown-race fix and regression test.")


# Replace the plaintext room stream with a mutually authenticated encrypted channel.
secure_channel_source = r'''package org.lweb.launcher;

import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import org.bouncycastle.crypto.InvalidCipherTextException;
import org.bouncycastle.crypto.digests.SHA256Digest;
import org.bouncycastle.crypto.generators.HKDFBytesGenerator;
import org.bouncycastle.crypto.modes.ChaCha20Poly1305;
import org.bouncycastle.crypto.params.AEADParameters;
import org.bouncycastle.crypto.params.HKDFParameters;
import org.bouncycastle.crypto.params.KeyParameter;
import org.bouncycastle.math.ec.rfc7748.X25519;
import org.bouncycastle.math.ec.rfc8032.Ed25519;

/** Mutually authenticated, forward-secret, encrypted point-to-point room channel. */
final class LwebSecureRoomChannel {
    static final int MAX_PLAINTEXT_BYTES = 4096;
    private static final int HELLO_BYTES = 190;
    private static final int MAX_RECORD_BYTES = MAX_PLAINTEXT_BYTES + 24;
    private static final byte[] MAGIC = new byte[] {'P','N',0,1};
    private static final byte[] SIGN_DOMAIN = "PICONET-ROOM-HELLO-v1".getBytes(StandardCharsets.US_ASCII);
    private static final byte[] KDF_INFO = "PICONET-ROOM-CHANNEL-v1".getBytes(StandardCharsets.US_ASCII);
    private final DataInputStream input;
    private final DataOutputStream output;
    private final byte[] sendKey, receiveKey;
    private long sendSequence, receiveSequence;

    private LwebSecureRoomChannel(InputStream input, OutputStream output, byte[] sendKey, byte[] receiveKey) {
        this.input = new DataInputStream(input);
        this.output = new DataOutputStream(output);
        this.sendKey = sendKey;
        this.receiveKey = receiveKey;
    }

    static LwebSecureRoomChannel establish(InputStream input, OutputStream output,
                                            byte[] identityPublicKey, byte[] identityPrivateSeed) throws IOException {
        if (input == null || output == null || identityPublicKey == null || identityPublicKey.length != 32
                || identityPrivateSeed == null || identityPrivateSeed.length != 32)
            throw new IOException("invalid room-channel identity or streams");
        byte[] privateSeed = identityPrivateSeed.clone();
        byte[] nodeId = LwebProtocol.nodeIdForPublicKey(identityPublicKey);
        byte[] ephemeralPrivate = new byte[32], ephemeralPublic = new byte[32], nonce = new byte[32];
        SecureRandom random = new SecureRandom();
        X25519.generatePrivateKey(random, ephemeralPrivate);
        X25519.generatePublicKey(ephemeralPrivate, 0, ephemeralPublic, 0);
        random.nextBytes(nonce);
        long now = System.currentTimeMillis();
        ByteBuffer body = ByteBuffer.allocate(126).order(ByteOrder.BIG_ENDIAN);
        body.put(MAGIC).put((byte) 1).put((byte) 1).put(nodeId).put(identityPublicKey)
                .put(ephemeralPublic).put(nonce).putLong(now);
        byte[] unsigned = body.array();
        byte[] signed = concat(SIGN_DOMAIN, unsigned);
        byte[] signature = new byte[64];
        Ed25519.sign(privateSeed, 0, signed, 0, signed.length, signature, 0);
        byte[] localHello = concat(unsigned, signature);
        Arrays.fill(privateSeed, (byte) 0);

        DataInputStream in = new DataInputStream(input);
        DataOutputStream out = new DataOutputStream(output);
        out.writeInt(localHello.length);
        out.write(localHello);
        out.flush();
        int peerLength = in.readInt();
        if (peerLength != HELLO_BYTES) throw new IOException("invalid room handshake length");
        byte[] peerHello = new byte[peerLength];
        in.readFully(peerHello);
        byte[] peerBody = Arrays.copyOf(peerHello, 126);
        ByteBuffer peer = ByteBuffer.wrap(peerBody).order(ByteOrder.BIG_ENDIAN);
        byte[] magic = new byte[4]; peer.get(magic);
        int version = peer.get() & 255, type = peer.get() & 255;
        byte[] peerNodeId = new byte[16], peerIdentityKey = new byte[32], peerEphemeral = new byte[32], peerNonce = new byte[32];
        peer.get(peerNodeId).get(peerIdentityKey).get(peerEphemeral).get(peerNonce);
        long peerTime = peer.getLong();
        long currentTime = System.currentTimeMillis();
        if (!Arrays.equals(magic, MAGIC) || version != 1 || type != 1) throw new IOException("unsupported room handshake version or type");
        if (!MessageDigest.isEqual(peerNodeId, LwebProtocol.nodeIdForPublicKey(peerIdentityKey))) throw new IOException("room peer identity does not match public key");
        if (MessageDigest.isEqual(nodeId, peerNodeId)) throw new IOException("self room connection rejected");
        if (peerTime < currentTime - 120_000L || peerTime > currentTime + 120_000L) throw new IOException("room handshake timestamp outside allowed window");
        byte[] peerSignature = Arrays.copyOfRange(peerHello, 126, 190);
        byte[] peerTranscript = concat(SIGN_DOMAIN, peerBody);
        if (!Ed25519.verify(peerSignature, 0, peerIdentityKey, 0, peerTranscript, 0, peerTranscript.length))
            throw new IOException("room peer identity signature invalid");

        byte[] shared = new byte[32];
        if (!X25519.calculateAgreement(ephemeralPrivate, 0, peerEphemeral, 0, shared, 0))
            throw new IOException("room ephemeral key agreement failed");
        if (allZero(shared)) throw new IOException("room ephemeral key agreement produced an invalid secret");
        byte[] lowHello = compare(nodeId, peerNodeId) < 0 ? localHello : peerHello;
        byte[] highHello = lowHello == localHello ? peerHello : localHello;
        byte[] salt = sha256(concat(lowHello, highHello));
        byte[] info = concat(KDF_INFO, compare(nodeId, peerNodeId) < 0 ? concat(nodeId, peerNodeId) : concat(peerNodeId, nodeId));
        byte[] material = new byte[64];
        HKDFBytesGenerator hkdf = new HKDFBytesGenerator(new SHA256Digest());
        hkdf.init(new HKDFParameters(shared, salt, info));
        hkdf.generateBytes(material, 0, material.length);
        Arrays.fill(ephemeralPrivate, (byte) 0);
        Arrays.fill(shared, (byte) 0);
        boolean localIsLow = compare(nodeId, peerNodeId) < 0;
        byte[] send = Arrays.copyOfRange(material, localIsLow ? 0 : 32, localIsLow ? 32 : 64);
        byte[] receive = Arrays.copyOfRange(material, localIsLow ? 32 : 0, localIsLow ? 64 : 32);
        Arrays.fill(material, (byte) 0);
        return new LwebSecureRoomChannel(input, output, send, receive);
    }

    synchronized void writeMessage(String message) throws IOException {
        if (message == null || message.isEmpty()) throw new IOException("room message is empty");
        final byte[] plaintext;
        try {
            ByteBuffer encoded = StandardCharsets.UTF_8.newEncoder().onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT).encode(java.nio.CharBuffer.wrap(message));
            if (encoded.remaining() > MAX_PLAINTEXT_BYTES) throw new IOException("room message exceeds 4096 UTF-8 bytes");
            plaintext = new byte[encoded.remaining()]; encoded.get(plaintext);
        } catch (CharacterCodingException e) { throw new IOException("room message is not valid UTF-8", e); }
        if (sendSequence == Long.MAX_VALUE) throw new IOException("room send sequence exhausted");
        byte[] counter = ByteBuffer.allocate(8).order(ByteOrder.BIG_ENDIAN).putLong(sendSequence).array();
        byte[] ciphertext = crypt(true, sendKey, nonce(sendSequence), counter, plaintext);
        output.writeInt(counter.length + ciphertext.length);
        output.write(counter); output.write(ciphertext); output.flush();
        sendSequence++;
    }

    String readMessage() throws IOException {
        int first = input.read();
        if (first == -1) return null;
        int length;
        try { length = (first << 24) | (input.readUnsignedByte() << 16) | (input.readUnsignedByte() << 8) | input.readUnsignedByte(); }
        catch (EOFException e) { throw new IOException("truncated encrypted room record length", e); }
        if (length < 24 || length > MAX_RECORD_BYTES) throw new IOException("invalid encrypted room record length");
        byte[] record = new byte[length]; input.readFully(record);
        long sequence = ByteBuffer.wrap(record, 0, 8).order(ByteOrder.BIG_ENDIAN).getLong();
        if (sequence != receiveSequence || receiveSequence == Long.MAX_VALUE) throw new IOException("encrypted room record replay or sequence gap");
        byte[] counter = Arrays.copyOf(record, 8);
        byte[] ciphertext = Arrays.copyOfRange(record, 8, record.length);
        byte[] plaintext = crypt(false, receiveKey, nonce(sequence), counter, ciphertext);
        receiveSequence++;
        try {
            return StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(plaintext)).toString();
        } catch (CharacterCodingException e) { throw new IOException("decrypted room message is not valid UTF-8", e); }
    }

    private static byte[] crypt(boolean encrypt, byte[] key, byte[] nonce, byte[] aad, byte[] input) throws IOException {
        ChaCha20Poly1305 cipher = new ChaCha20Poly1305();
        cipher.init(encrypt, new AEADParameters(new KeyParameter(key), 128, nonce, aad));
        byte[] result = new byte[cipher.getOutputSize(input.length)];
        int length = cipher.processBytes(input, 0, input.length, result, 0);
        try { length += cipher.doFinal(result, length); }
        catch (InvalidCipherTextException e) { throw new IOException("encrypted room record authentication failed", e); }
        return Arrays.copyOf(result, length);
    }

    private static byte[] nonce(long sequence) { return ByteBuffer.allocate(12).order(ByteOrder.BIG_ENDIAN).putInt(0).putLong(sequence).array(); }
    private static byte[] sha256(byte[] input) { try { return MessageDigest.getInstance("SHA-256").digest(input); } catch (Exception e) { throw new IllegalStateException(e); } }
    private static boolean allZero(byte[] value) { int result = 0; for (byte b : value) result |= b; return result == 0; }
    private static int compare(byte[] a, byte[] b) { for (int i=0;i<a.length;i++) { int x=a[i]&255,y=b[i]&255; if(x!=y)return x<y?-1:1; } return 0; }
    private static byte[] concat(byte[]... values) { int n=0; for(byte[] v:values)n+=v.length; byte[] out=new byte[n]; int p=0; for(byte[] v:values){System.arraycopy(v,0,out,p,v.length);p+=v.length;} return out; }
}
'''
secure_path = root / "app/src/main/java/org/lweb/launcher/LwebSecureRoomChannel.java"
secure_path.write_text(secure_channel_source, encoding="utf-8")

secure_test_source = r'''package org.lweb.launcher;

import static org.junit.Assert.*;
import java.net.ServerSocket;
import java.net.Socket;
import java.security.SecureRandom;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.bouncycastle.math.ec.rfc8032.Ed25519;
import org.junit.Test;

public class LwebSecureRoomChannelTest {
    private static final class Identity {
        final byte[] seed = new byte[32];
        final byte[] publicKey = new byte[32];
        Identity() { new SecureRandom().nextBytes(seed); Ed25519.generatePublicKey(seed, 0, publicKey, 0); }
    }

    @Test public void establishesMutualIdentityAndEncryptsBidirectionalMessages() throws Exception {
        Identity a = new Identity(), b = new Identity();
        try (ServerSocket listener = new ServerSocket(0);
             Socket clientSocket = new Socket("127.0.0.1", listener.getLocalPort());
             Socket serverSocket = listener.accept()) {
            clientSocket.setSoTimeout(5000); serverSocket.setSoTimeout(5000);
            ExecutorService pool = Executors.newFixedThreadPool(2);
            try {
                Future<LwebSecureRoomChannel> server = pool.submit(() ->
                        LwebSecureRoomChannel.establish(serverSocket.getInputStream(), serverSocket.getOutputStream(), b.publicKey, b.seed));
                Future<LwebSecureRoomChannel> client = pool.submit(() ->
                        LwebSecureRoomChannel.establish(clientSocket.getInputStream(), clientSocket.getOutputStream(), a.publicKey, a.seed));
                LwebSecureRoomChannel serverChannel = server.get(7, TimeUnit.SECONDS);
                LwebSecureRoomChannel clientChannel = client.get(7, TimeUnit.SECONDS);
                clientChannel.writeMessage("hello from A");
                assertEquals("hello from A", serverChannel.readMessage());
                serverChannel.writeMessage("reply from B");
                assertEquals("reply from B", clientChannel.readMessage());
                clientChannel.writeMessage("unicode ✓ 🌐");
                assertEquals("unicode ✓ 🌐", serverChannel.readMessage());
                try { clientChannel.writeMessage(new String(new char[4097]).replace('\0', 'x')); fail("oversized message must be rejected"); }
                catch (java.io.IOException expected) { assertTrue(expected.getMessage().contains("4096")); }
            } finally { pool.shutdownNow(); }
        }
    }

    @Test public void rejectsHandshakeSignedByAKeyDifferentFromAdvertisedIdentity() throws Exception {
        Identity local = new Identity(), claimed = new Identity(), signer = new Identity();
        try (ServerSocket listener = new ServerSocket(0);
             Socket client = new Socket("127.0.0.1", listener.getLocalPort());
             Socket server = listener.accept()) {
            ExecutorService pool = Executors.newSingleThreadExecutor();
            try {
                Future<Boolean> result = pool.submit(() -> {
                    try {
                        LwebSecureRoomChannel.establish(server.getInputStream(), server.getOutputStream(), local.publicKey, local.seed);
                        return false;
                    } catch (java.io.IOException expected) { return true; }
                });
                byte[] body = java.nio.ByteBuffer.allocate(126)
                        .put(new byte[]{'P','N',0,1}).put((byte)1).put((byte)1)
                        .put(LwebProtocol.nodeIdForPublicKey(claimed.publicKey)).put(claimed.publicKey)
                        .put(new byte[32]).put(new byte[32]).putLong(System.currentTimeMillis()).array();
                byte[] domain = "PICONET-ROOM-HELLO-v1".getBytes(java.nio.charset.StandardCharsets.US_ASCII);
                byte[] transcript = new byte[domain.length + body.length];
                System.arraycopy(domain, 0, transcript, 0, domain.length);
                System.arraycopy(body, 0, transcript, domain.length, body.length);
                byte[] signature = new byte[64]; Ed25519.sign(signer.seed, 0, transcript, 0, transcript.length, signature, 0);
                client.getOutputStream().write(java.nio.ByteBuffer.allocate(4).putInt(190).array());
                client.getOutputStream().write(body); client.getOutputStream().write(signature); client.getOutputStream().flush();
                assertTrue(result.get(5, TimeUnit.SECONDS));
            } finally { pool.shutdownNow(); }
        }
    }
}
'''
secure_test_path = root / "app/src/test/java/org/lweb/launcher/LwebSecureRoomChannelTest.java"
secure_test_path.parent.mkdir(parents=True, exist_ok=True)
secure_test_path.write_text(secure_test_source, encoding="utf-8")

room_socket_path = root / "app/src/main/java/org/lweb/launcher/LwebRoomSocket.java"
room_socket = room_socket_path.read_text(encoding="utf-8")
def secure_socket_replace(old: str, new: str, label: str) -> None:
    global room_socket
    count = room_socket.count(old)
    if count != 1: raise SystemExit(f"secure room socket {label}: expected one match, found {count}")
    room_socket = room_socket.replace(old, new, 1)

secure_socket_replace(
    "/** Single-peer, bounded text transport. Frames are plaintext and are not authenticated. */",
    "/** Single-peer room transport; plaintext fallback is intentionally unsupported. */",
    "socket documentation",
)
secure_socket_replace(
    "import java.io.InputStream;\nimport java.io.OutputStream;\n",
    "",
    "plaintext stream imports",
)
secure_socket_replace(
    "    private volatile OutputStream output;\n",
    "",
    "obsolete socket output field",
)
secure_socket_replace(
    "    private final ServerSocketFactory serverSocketFactory;\n",
    "    private final ServerSocketFactory serverSocketFactory;\n"
    "    private final byte[] identityPublicKey;\n"
    "    private final byte[] identityPrivateSeed;\n"
    "    private volatile LwebSecureRoomChannel secureChannel;\n",
    "identity state",
)
secure_socket_replace(
    "    public LwebRoomSocket(Listener listener) { this(listener, ServerSocket::new); }\n\n"
    "    LwebRoomSocket(Listener listener, ServerSocketFactory serverSocketFactory) {\n"
    "        if (serverSocketFactory == null) throw new IllegalArgumentException(\"server socket factory is required\");\n"
    "        this.listener = listener;\n"
    "        this.serverSocketFactory = serverSocketFactory;\n"
    "    }\n",
    "    public LwebRoomSocket(Listener listener, byte[] identityPublicKey, byte[] identityPrivateSeed) {\n"
    "        this(listener, ServerSocket::new, identityPublicKey, identityPrivateSeed);\n"
    "    }\n\n"
    "    LwebRoomSocket(Listener listener, ServerSocketFactory serverSocketFactory) {\n"
    "        this(listener, serverSocketFactory, null, null);\n"
    "    }\n\n"
    "    LwebRoomSocket(Listener listener, ServerSocketFactory serverSocketFactory,\n"
    "                   byte[] identityPublicKey, byte[] identityPrivateSeed) {\n"
    "        if (serverSocketFactory == null) throw new IllegalArgumentException(\"server socket factory is required\");\n"
    "        if ((identityPublicKey == null) != (identityPrivateSeed == null)\n"
    "                || (identityPublicKey != null && (identityPublicKey.length != 32 || identityPrivateSeed.length != 32)))\n"
    "            throw new IllegalArgumentException(\"room identity must contain a 32-byte public key and private seed\");\n"
    "        this.listener = listener;\n"
    "        this.serverSocketFactory = serverSocketFactory;\n"
    "        this.identityPublicKey = identityPublicKey == null ? null : identityPublicKey.clone();\n"
    "        this.identityPrivateSeed = identityPrivateSeed == null ? null : identityPrivateSeed.clone();\n"
    "    }\n",
    "identity constructor",
)
secure_socket_replace(
    "        socket = incoming;\n"
    "        output = incoming.getOutputStream();\n"
    "        status(\"ROOM SOCKET CONNECTED: \" + incoming.getRemoteSocketAddress());\n",
    "        socket = incoming;\n"
    "        secureChannel = null;\n"
    "        incoming.setSoTimeout(10000);\n"
    "        status(\"ROOM SOCKET TCP CONNECTED; authenticating peer identity\");\n",
    "accept secure handshake",
)
secure_socket_replace(
    "    private void readLoop(Socket current) {\n"
    "        try (InputStream input = current.getInputStream()) {\n"
    "            while (running && current == socket) {\n"
    "                byte[] frame = LwebRoomFrameCodec.readFrame(input);\n"
    "                if (frame == null) break;\n"
    "                String message = LwebRoomFrameCodec.decode(frame);\n"
    "                if (listener != null) listener.onMessage(message);\n"
    "            }\n"
    "        } catch (IOException error) {\n"
    "            if (running && current == socket) status(\"ROOM SOCKET DISCONNECTED: \" + error.getMessage());\n"
    "        } finally {\n"
    "            synchronized (this) {\n"
    "                if (socket == current) {\n"
    "                    socket = null;\n"
    "                    output = null;\n"
    "                    closeQuietly(current);\n"
    "                    if (!serverMode) running = false;\n"
    "                }\n"
    "            }\n"
    "        }\n"
    "    }\n",
    "    private void readLoop(Socket current) {\n"
    "        try {\n"
    "            if (identityPublicKey == null || identityPrivateSeed == null)\n"
    "                throw new IOException(\"room transport has no local Ed25519 identity; plaintext fallback is disabled\");\n"
    "            LwebSecureRoomChannel established = LwebSecureRoomChannel.establish(\n"
    "                    current.getInputStream(), current.getOutputStream(), identityPublicKey, identityPrivateSeed);\n"
    "            current.setSoTimeout(0);\n"
    "            synchronized (this) {\n"
    "                if (!running || socket != current) { closeQuietly(current); return; }\n"
    "                secureChannel = established;\n"
    "            }\n"
    "            status(\"ROOM SOCKET AUTHENTICATED: Ed25519 identity verified; ChaCha20-Poly1305 channel established\");\n"
    "            while (running && current == socket) {\n"
    "                String message = established.readMessage();\n"
    "                if (message == null) break;\n"
    "                if (listener != null) listener.onMessage(message);\n"
    "            }\n"
    "        } catch (IOException error) {\n"
    "            if (running && current == socket) status(\"ROOM SOCKET DISCONNECTED: \" + error.getMessage());\n"
    "        } finally {\n"
    "            synchronized (this) {\n"
    "                if (socket == current) {\n"
    "                    socket = null;\n"
    "                    secureChannel = null;\n"
    "                    closeQuietly(current);\n"
    "                    if (!serverMode) running = false;\n"
    "                }\n"
    "            }\n"
    "        }\n"
    "    }\n",
    "authenticated read loop",
)
output_reset = "            output = null;\n"
if room_socket.count(output_reset) != 1:
    raise SystemExit("secure room socket send output reset changed unexpectedly")
room_socket = room_socket.replace(output_reset, "")
secure_socket_replace(
    "        if (!isConnected() || output == null) { status(\"ROOM SOCKET: not connected\"); return false; }\n"
    "        final byte[] frame;\n"
    "        try { frame = LwebRoomFrameCodec.encode(message); }\n"
    "        catch (IllegalArgumentException error) { status(\"ROOM SOCKET SEND REJECTED: \" + error.getMessage()); return false; }\n"
    "        try {\n"
    "            output.write(frame);\n"
    "            output.flush();\n"
    "            status(\"SENT: \" + message);\n"
    "            return true;\n"
    "        } catch (IOException error) {\n",
    "        LwebSecureRoomChannel channel = secureChannel;\n"
    "        if (!isConnected() || channel == null) { status(\"ROOM SOCKET: no authenticated encrypted peer session\"); return false; }\n"
    "        try {\n"
    "            channel.writeMessage(message);\n"
    "            status(\"SENT encrypted room message (\" + message.length() + \" characters)\");\n"
    "            return true;\n"
    "        } catch (IOException error) {\n",
    "encrypted send",
)
secure_socket_replace(
    "        return current != null && current.isConnected() && !current.isClosed() && !current.isOutputShutdown();\n",
    "        return current != null && current.isConnected() && !current.isClosed() && !current.isOutputShutdown() && secureChannel != null;\n",
    "authenticated connected state",
)
secure_socket_replace(
    "        output = null;\n        io.shutdownNow();\n",
    "        secureChannel = null;\n        io.shutdownNow();\n",
    "close secure channel",
)
room_socket_path.write_text(room_socket, encoding="utf-8")

# Both Android transports use the persistent local Ed25519 identity. No plaintext fallback.
for controller_name in ("LwebWifiAwareController.java", "LwebWifiDirectController.java"):
    controller_path = root / "app/src/main/java/org/lweb/launcher" / controller_name
    controller = controller_path.read_text(encoding="utf-8")
    if controller_name == "LwebWifiAwareController.java":
        old = "new LwebRoomSocket(newSocketListener())"
        new = "new LwebRoomSocket(newSocketListener(), LwebIdentity.getPublicKey(context), LwebIdentity.getPrivateKey(context))"
        if controller.count(old) != 2: raise SystemExit("Wi-Fi Aware socket constructors changed unexpectedly")
        controller = controller.replace(old, new)
    else:
        old = "                @Override public void onMessage(String message) { if (listener != null) listener.onMessage(message); }\n            });"
        new = "                @Override public void onMessage(String message) { if (listener != null) listener.onMessage(message); }\n            }, LwebIdentity.getPublicKey(context), LwebIdentity.getPrivateKey(context));"
        if controller.count(old) != 1: raise SystemExit("Wi-Fi Direct socket constructor changed unexpectedly")
        controller = controller.replace(old, new)
    controller_path.write_text(controller, encoding="utf-8")

# Remove obsolete plaintext warnings; keep the explicit limitation about relay/membership.
main_path = root / "app/src/main/java/org/lweb/launcher/MainActivity.java"
main = main_path.read_text(encoding="utf-8")
old = "ROOM CHAT\\n\\nNo messages yet. Room socket messages are currently plaintext and unauthenticated."
new = "ROOM CHAT\\n\\nNo messages yet. Messages are delivered only after an authenticated encrypted peer channel is established."
if main.count(old) != 1: raise SystemExit("room chat security copy changed unexpectedly")
main = main.replace(old, new, 1)
old = "Current Wi-Fi room messages are plaintext and do not authenticate message senders or provide end-to-end encryption. Do not send passwords, private keys, health, financial, or other sensitive information."
new = "Wi-Fi room links authenticate Ed25519 peer identities and encrypt each connection with ephemeral X25519 key agreement and ChaCha20-Poly1305. Relay forwarding and room-wide membership authorization are not yet enabled."
if main.count(old) != 1: raise SystemExit("settings security copy changed unexpectedly")
main = main.replace(old, new, 1)
main_path.write_text(main, encoding="utf-8")
