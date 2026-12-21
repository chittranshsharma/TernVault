package app.ternvault.viewer;

import android.app.AlertDialog;
import android.content.*;
import android.database.Cursor;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.text.style.*;
import android.net.Uri;
import android.os.*;
import android.provider.OpenableColumns;
import android.text.*;
import android.text.format.Formatter;
import android.util.Base64;
import android.view.*;
import android.widget.*;
import com.chaquo.python.*;
import com.chaquo.python.android.AndroidPlatform;
import java.io.*;
import java.util.Locale;
import java.util.concurrent.*;
import java.util.function.Consumer;
import org.json.*;

/** The vault stays on the phone. The worker serializes user actions while sync runs independently. */
public final class VaultActivity extends Page {
    private static final int IMPORT = 10, SAVE = 11, VIEW = 12;
    private static final ExecutorService worker = Executors.newSingleThreadExecutor();
    private static PyObject bridge;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private JSONObject state, selected;
    private TextView status;
    private LinearLayout rows;
    private EditText search;
    private boolean busy, stopped, external, authenticating, listing;
    private volatile int epoch;
    private int mode, limit;
    private String query = "";
    private Runnable back = this::finish;
    private final Runnable timeout = this::lock;

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        getWindow().setStatusBarColor(NAVY);
        getWindow().setNavigationBarColor(getColor(R.color.surface));
        show("Your vault");
        status.setText("Opening Ternvault…");
        call("lock", obj(), this::home);
    }

    private static JSONObject obj(Object... pairs) {
        JSONObject result = new JSONObject();
        try {
            for (int i = 0; i < pairs.length; i += 2) result.put((String)pairs[i], pairs[i+1]);
        } catch (JSONException e) { throw new IllegalArgumentException(); }
        return result;
    }

    private void show(String title) {
        listing = false;
        if (state != null && state.optBoolean("sample"))
            getWindow().clearFlags(WindowManager.LayoutParams.FLAG_SECURE);
        else getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        screen(title);
        status = text("", 14, false);
        status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
    }

    private void message(String msg) {
        status.setText(msg);
        Toast.makeText(this, msg, Toast.LENGTH_LONG).show();
    }

    private void call(String op, JSONObject data, Consumer<JSONObject> next) {
        if (busy) return;
        busy = true;
        if (!op.equals("state") && !op.equals("preview") && !op.equals("save")) status.setText(switch(op) {
            case "begin" -> "Requesting a Telegram code…";
            case "confirm", "join" -> "Checking Saved Messages…";
            case "add" -> "Encrypting file…";
            case "save" -> "Verifying file…";
            default -> "Opening vault…";
        });
        int attempt = epoch;
        worker.execute(() -> {
            try {
                if (bridge == null) {
                    if (!Python.isStarted()) Python.start(new AndroidPlatform(getApplicationContext()));
                    bridge = Python.getInstance().getModule("ternvault.mobile").get("Bridge")
                            .call(new File(getFilesDir(), "vaults").getAbsolutePath());
                }
                if (op.equals("sample")) {
                    for (String part : new String[]{"index", "block"}) {
                        try (InputStream input = getAssets().open("example." + part)) {
                            ByteArrayOutputStream out = new ByteArrayOutputStream();
                            byte[] buffer = new byte[8192];
                            int n;
                            while ((n = input.read(buffer)) != -1) out.write(buffer, 0, n);
                            data.put(part, Base64.encodeToString(out.toByteArray(), Base64.NO_WRAP));
                        }
                    }
                }
                JSONObject result;
                if (op.equals("add") || op.equals("save")) {
                    Uri uri = Uri.parse(data.getString("uri"));
                    try (ParcelFileDescriptor file = getContentResolver().openFileDescriptor(uri,
                            op.equals("add") ? "r" : "wt")) {
                        data.put("fd", file.getFd());
                        result = request(op, data);
                        if (file.canDetectErrors()) file.checkError();
                    }
                } else result = request(op, data);
                ui.post(() -> {
                    if (attempt != epoch || isDestroyed()) return;
                    busy = false;
                    if (result.has("error")) message(result.optString("error"));
                    else next.accept(result);
                });
            } catch (Exception e) {
                ui.post(() -> {
                    if (attempt != epoch || isDestroyed()) return;
                    busy = false;
                    message("Could not open this item. Check the file and restart Ternvault if needed.");
                    if (bridge == null) action("Retry", true, this::lock);
                });
            }
        });
    }

    private static JSONObject request(String op, JSONObject data) throws JSONException {
        return new JSONObject(bridge.callAttr("request", op, data.toString()).toString());
    }

    private void lock() {
        VaultProvider.revoke();
        epoch++;
        busy = external = authenticating = false;
        selected = state = null;
        mode = 0;
        query = "";
        back = this::finish;
        show("Your vault");
        call("lock", obj(), this::home);
    }

    private EditText field(String hint, int type) {
        EditText input = place(new EditText(this), -2, 10);
        input.setHint(hint);
        input.setContentDescription(hint);
        input.setSingleLine();
        input.setInputType(type);
        input.setMinHeight(dp(52));
        input.setSaveEnabled(false);
        input.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        return input;
    }

    private EditText secret(String hint) {
        return field(hint, InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
    }

    private String value(EditText field) { return field.getText().toString(); }

    private void home(JSONObject result) {
        authenticating = false;
        state = null;
        back = this::finish;
        JSONArray profiles = result.optJSONArray("profiles");
        show(profiles.length() == 0 ? "Your vault, on this phone" : "Welcome back");
        status.setText(profiles.length() == 0 ?
            "Sign in to find your files in Telegram, or start a vault here and connect later." :
            "Choose a vault to unlock its offline files and resume sync.");
        ImageView coast = place(new ImageView(this), -2, 20);
        coast.setImageResource(R.drawable.coast);
        coast.setAdjustViewBounds(true);
        for (int i = 0; i < profiles.length(); i++) {
            String name = profiles.optString(i);
            action("Unlock " + name, i == 0, () -> unlock(name, null));
        }
        action("Sign in with Telegram", profiles.length() == 0, this::login);
        action("Create a vault", false, () -> unlock(null, null));
        action("Explore a sample vault", false, () -> call("sample", obj(), this::library));
        action("Open a .tern file", false, () -> startActivity(new Intent(this, Viewer.class)));
    }

    private void login() {
        authenticating = true;
        show("Sign in with Telegram");
        status.setText(state == null ?
            "Use your API credentials from my.telegram.org. Ternvault looks for encrypted vaults in Saved Messages." :
            "Connecting syncs this vault and its encrypted history to Saved Messages. Use your credentials from my.telegram.org.");
        EditText api = field("API ID", InputType.TYPE_CLASS_NUMBER);
        EditText hash = secret("API hash");
        EditText phone = field("Phone with country code", InputType.TYPE_CLASS_PHONE);
        action("Send login code", true, () -> call("begin", obj("api", value(api), "secret", value(hash),
                "phone", value(phone)), ignored -> code(false)));
        action("Cancel", false, this::cancel);
        back = this::cancel;
    }

    private void cancel() {
        authenticating = false;
        call("cancel", obj(), result -> { if (state == null) home(result); else library(result); });
    }

    private void code(boolean password) {
        show(password ? "Two-step verification" : "Check Telegram");
        status.setText(password ? "Enter your Telegram two-step password." :
            "Enter the code Telegram sent you. You can switch apps to read it.");
        EditText field = secret(password ? "Telegram password" : "Login code");
        action("Verify", true, () -> call("confirm", obj(password ? "password" : "code", value(field)), res -> {
            if (res.optBoolean("twoFactor")) code(true);
            else if (res.has("tags")) choose(res.optJSONArray("tags"));
            else library(res);
        }));
        action("Start over", false, this::login);
        action("Cancel", false, this::cancel);
    }

    private void choose(JSONArray tags) {
        show("Choose a vault");
        status.setText(tags.length() > 0 ?
            "Match the vault ID in Settings on your other device. The first sync downloads all encrypted files and history." :
            "No synced vaults found. Enable sync on your computer, or start a new synced vault here.");
        for (int i = 0; i < tags.length(); i++) {
            String tag = tags.optString(i);
            action(tag, i == 0, () -> unlock(null, tag));
        }
        action("Create a synced vault", tags.length() == 0, () -> unlock(null, ""));
        action("Cancel", false, this::cancel);
        back = this::cancel;
    }

    private void unlock(String name, String tag) {
        boolean joining = tag != null && !tag.isEmpty();
        boolean create = name == null && !joining;
        show(joining ? "Open synced vault" : create ? "Create a vault" : "Unlock " + name);
        status.setText(joining ? "Use the vault passphrase from your other device." :
            create ? "Choose at least 12 characters. Keep your passphrase safe. It cannot be reset." :
            "Unlock your files with your vault passphrase.");
        EditText alias = name == null ? field("Local vault name", InputType.TYPE_CLASS_TEXT) : null;
        EditText pass = secret("Vault passphrase");
        EditText again = create ? secret("Confirm passphrase") : null;
        action(joining ? "Open and sync" : create ? (tag == null ? "Create vault" : "Create and sync") : "Unlock", true, () -> {
            if (create && !value(pass).equals(value(again))) { message("Passphrases must match."); return; }
            call(joining ? "join" : create ? "create" : "open", obj("name", name == null ? value(alias) : name,
                    "password", value(pass), "tag", tag, "link", tag != null), this::library);
        });
        action("Cancel", false, this::cancel);
        back = this::cancel;
    }

    private final Runnable tick = new Runnable() {
        @Override public void run() {
            if (stopped) return;
            if (state != null && state.optBoolean("syncing") && !busy) {
                int version = epoch;
                worker.execute(() -> {
                    if (version != epoch) return;
                    try {
                        JSONObject fresh = request("state", obj());
                        ui.post(() -> {
                            if (!listing || busy || version != epoch || !fresh.has("rows")) return;
                            if (!fresh.optJSONArray("rows").toString().equals(state.optJSONArray("rows").toString())) {
                                state = fresh;
                                render();
                            }
                            status.setText(fresh.optString("status"));
                        });
                    } catch (Exception ignored) { /* Retry on next tick. */ }
                });
            }
            ui.postDelayed(this, 3000);
        }
    };

    private void library(JSONObject result) {
        authenticating = false;
        state = result;
        selected = null;
        show(result.optString("name").equals(".sample") ? "Sample vault" : result.optString("name"));
        listing = true;
        status.setText(result.optString("status"));
        LinearLayout tools = place(new LinearLayout(this), -2, 10);
        if (!result.optBoolean("sample")) {
            compact(tools, "Add file", () -> {
                external = true;
                startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*")
                        .addCategory(Intent.CATEGORY_OPENABLE), IMPORT);
            });
            compact(tools, "Sync", this::settings);
        }
        compact(tools, "Lock", this::lock);
        search = field("Search files and folders", InputType.TYPE_CLASS_TEXT);
        search.setText(query);
        LinearLayout tabs = place(new LinearLayout(this), -2, 8);
        for (int i = 0; i < 3; i++) {
            int tab = i;
            Button tabButton = compact(tabs, new String[]{"Files", "Starred", "History"}[i], () -> {
                mode = tab;
                library(state);
            });
            tabButton.setSelected(mode == i);
            if (mode == i) {
                tabButton.setTypeface(Typeface.DEFAULT_BOLD);
                GradientDrawable background = new GradientDrawable();
                background.setColor(getColor(R.color.secondary));
                background.setCornerRadius(dp(14));
                tabButton.setBackground(background);
            }
        }
        rows = place(new LinearLayout(this), -2, 12);
        rows.setOrientation(LinearLayout.VERTICAL);
        limit = 60;
        search.addTextChangedListener(new TextWatcher() {
            public void beforeTextChanged(CharSequence s, int a, int b, int c) {}
            public void onTextChanged(CharSequence s, int a, int b, int c) {}
            public void afterTextChanged(Editable s) { query = s.toString(); limit = 60; render(); }
        });
        render();
        back = this::lock;
    }

    private Button compact(LinearLayout group, String title, Runnable run) {
        Button b = new Button(this, null, android.R.attr.borderlessButtonStyle);
        b.setText(title);
        b.setAllCaps(false);
        b.setTextSize(15);
        b.setTextColor(getColor(R.color.action));
        b.setMinHeight(dp(48));
        b.setPadding(dp(3), 0, dp(3), 0);
        b.setOnClickListener(v -> { if (!busy) run.run(); });
        group.addView(b, new LinearLayout.LayoutParams(0, -2, 1));
        return b;
    }

    private void render() {
        rows.removeAllViews();
        JSONArray files = state.optJSONArray("rows");
        int count = 0;
        for (int i = 0; i < files.length(); i++) {
            JSONObject row = files.optJSONObject(i);
            if (row.optBoolean("active") == (mode == 2) || (mode == 1 && !row.optBoolean("starred"))) continue;
            String path = row.optString("path");
            if (!path.toLowerCase(Locale.ROOT).contains(query.toLowerCase(Locale.ROOT))) continue;
            if (++count > limit) { compactRow("Show more", () -> { limit += 60; render(); }); return; }
            TextView item = compactRow((row.optBoolean("starred") ? "★  " : "") + path + "\n" +
                    Formatter.formatFileSize(this, row.optLong("size")) + "   ·   " +
                    android.text.format.DateUtils.getRelativeTimeSpanString(row.optLong("time")), () -> detail(row));
            SpannableString formatted = new SpannableString(item.getText());
            int split = formatted.toString().indexOf('\n');
            formatted.setSpan(new StyleSpan(Typeface.BOLD), 0, split, 0);
            formatted.setSpan(new RelativeSizeSpan(0.875f), split, formatted.length(), 0);
            formatted.setSpan(new ForegroundColorSpan(getColor(R.color.body)), split, formatted.length(), 0);
            item.setCompoundDrawablesWithIntrinsicBounds(R.drawable.document, 0, 0, 0);
            item.setCompoundDrawablePadding(dp(14));
            item.setText(formatted);
            item.setLineSpacing(dp(3), 1);
        }
        if (count == 0) compactRow(!query.isEmpty() ? "No matching files" :
                mode == 2 ? "Older versions and removed files appear here." :
                mode == 1 ? "Star a file to find it here." : "Add a file or wait for sync to finish.", null);
    }

    private TextView compactRow(String title, Runnable task) {
        TextView item = new TextView(this);
        item.setText(title);
        item.setTextColor(getColor(R.color.heading));
        item.setTextSize(16);
        item.setPadding(dp(6), dp(15), dp(6), dp(15));
        item.setMinHeight(dp(52));
        if (task != null) {
            item.setOnClickListener(v -> { if (!busy) task.run(); });
            item.setBackgroundResource(android.R.drawable.list_selector_background);
        }
        rows.addView(item, -1, -2);
        View line = new View(this);
        line.setBackgroundColor(getColor(R.color.secondary));
        rows.addView(line, -1, dp(1));
        return item;
    }

    private void detail(JSONObject row) {
        selected = row;
        show(row.optString("path"));
        status.setText(Formatter.formatFileSize(this, row.optLong("size")) + "  ·  " +
                new java.util.Date(row.optLong("time")));
        JSONObject data = obj("id", row.optString("id"));
        if (row.optString("path").toLowerCase(Locale.ROOT).matches(".*\\.(txt|md|csv|json|log)$")) {
            TextView preview = text("Reading…", 16, false);
            call("preview", data, result -> preview.setText(result.optString("text") +
                    (result.optBoolean("truncated") ? "\n…" : "")));
        }
        action("Open with another app", true, () -> {
            Uri uri = VaultProvider.share(bridge, state.optString("token"), row);
            Intent intent = new Intent(Intent.ACTION_VIEW).setDataAndType(uri, getContentResolver().getType(uri))
                    .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            try {
                external = true;
                startActivityForResult(Intent.createChooser(intent, "Open a read-only copy"), VIEW);
            } catch (ActivityNotFoundException e) { external = false; message("No compatible viewer installed."); }
        });
        action("Save a copy", false, () -> {
            external = true;
            startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT).setType("*/*")
                    .addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_TITLE,
                            new File(row.optString("path")).getName()), SAVE);
        });
        if (row.optBoolean("active")) {
            action(row.optBoolean("starred") ? "Unstar" : "Star", false, () -> call("star", data, this::library));
            action("Move to history", false, () -> new AlertDialog.Builder(this).setTitle("Remove this file?")
                    .setMessage("It will move to History on synced devices. You can restore it later.")
                    .setNegativeButton("Cancel", null)
                    .setPositiveButton("Remove", (d, i) -> call("trash", data, this::library)).show());
        } else action("Restore a copy", false, () -> call("restore", data, this::library));
        action("Back to files", false, this::refresh);
        back = this::refresh;
    }

    private void refresh() {
        VaultProvider.revoke();
        call("state", obj(), this::library);
    }

    private void settings() {
        show("Telegram sync");
        status.setText("Vault ID  " + state.optString("tag"));
        if (state.optBoolean("linked")) {
            text(state.optString("account") + "  ·  " + state.optString("status"), 17, true);
            text("Files and history sync automatically while unlocked. Locking keeps your encrypted copy offline.", 16, false);
            if (state.optBoolean("syncing")) action("Sync now", true, () -> call("retry", obj(), this::library));
            action(state.optBoolean("syncing") ? "Pause sync" : "Resume sync", false,
                    () -> call("toggle", obj(), this::library));
            action("Disconnect", false, () -> new AlertDialog.Builder(this).setTitle("Forget this session?")
                    .setMessage("Files stay on the phone and in Saved Messages. Revoke this session in Telegram Devices too.")
                    .setNegativeButton("Cancel", null)
                    .setPositiveButton("Disconnect", (d,i) -> call("disconnect", obj(), this::library)).show());
        } else {
            text("Connect to sync this vault with your computer. To open an existing Telegram vault, lock and sign in from the first screen.", 16, false);
            action("Connect Telegram", true, this::login);
        }
        action("Back to files", false, this::refresh);
        back = this::refresh;
    }

    @Override protected void onActivityResult(int request, int code, Intent result) {
        super.onActivityResult(request, code, result);
        external = false;
        if (request == VIEW) return;
        if (state == null || code != RESULT_OK || result == null || result.getData() == null) return;
        Uri uri = result.getData();
        if (!"content".equals(uri.getScheme()) || "app.ternvault.viewer.files".equals(uri.getAuthority())) return;
        if (request == SAVE && selected != null) {
            call("save", obj("uri", uri, "id", selected.optString("id")), res -> message("Copy saved."));
        } else if (request == IMPORT) {
            try (Cursor c = getContentResolver().query(uri,
                    new String[]{OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE}, null, null, null)) {
                if (c == null || !c.moveToFirst()) throw new IOException();
                String name = c.getString(0);
                long size = c.isNull(1) ? -1 : c.getLong(1);
                show("Add file");
                status.setText("Use a folder path like Trips/Photo.jpg to keep files together. An existing path creates a new version.");
                EditText path = field("Path in vault", InputType.TYPE_CLASS_TEXT);
                path.setText(name);
                action("Add to vault", true, () -> {
                    JSONObject data = obj("uri", uri, "path", value(path), "size", size);
                    JSONArray files = state.optJSONArray("rows");
                    for (int i = 0; i < files.length(); i++) {
                        JSONObject row = files.optJSONObject(i);
                        if (row.optBoolean("active") && row.optString("path").equals(value(path))) {
                            try { data.put("expected", row.optString("id")); } catch (JSONException ignored) {}
                        }
                    }
                    mode = 0;
                    query = "";
                    call("add", data, this::library);
                });
                action("Cancel", false, this::refresh);
                back = this::refresh;
            } catch (Exception e) { message("Choose a readable file from device storage."); }
        }
    }

    @Override public void onBackPressed() { if (!busy) back.run(); }

    @Override protected void onStart() {
        super.onStart();
        stopped = false;
        ui.removeCallbacks(timeout);
        ui.post(tick);
    }

    @Override protected void onStop() {
        super.onStop();
        stopped = true;
        ui.removeCallbacks(tick);
        if (external || authenticating) ui.postDelayed(timeout, 300000);
        else if (state != null || busy) lock();
    }

    @Override protected void onDestroy() {
        ui.removeCallbacksAndMessages(null);
        VaultProvider.revoke();
        epoch++;
        worker.execute(() -> { if (bridge != null) bridge.callAttr("request", "lock", "{}"); });
        super.onDestroy();
    }
}
