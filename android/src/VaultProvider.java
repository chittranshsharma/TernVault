package app.ternvault.viewer;

import android.content.*;
import android.database.*;
import android.net.Uri;
import android.os.*;
import android.os.storage.StorageManager;
import android.provider.OpenableColumns;
import android.system.*;
import android.webkit.MimeTypeMap;
import com.chaquo.python.PyObject;
import java.io.*;
import java.util.Locale;
import org.json.JSONObject;

/** A read-only, single-version, revocable grant for Android's Open with picker. */
public final class VaultProvider extends ContentProvider {
    private record Grant(Uri uri, PyObject bridge, String token, String id, String name, long size) {}
    private static volatile Grant current;
    private Handler handler;

    @Override public boolean onCreate() {
        HandlerThread thread = new HandlerThread("VaultReader");
        thread.start();
        handler = new Handler(thread.getLooper());
        return true;
    }

    static Uri share(PyObject bridge, String token, JSONObject row) {
        String path = row.optString("path");
        String id = row.optString("id");
        Uri uri = new Uri.Builder().scheme("content").authority("app.ternvault.viewer.files")
                .appendPath(token).appendPath(id).build();
        current = new Grant(uri, bridge, token, id, path.substring(path.lastIndexOf('/')+1), row.optLong("size"));
        return uri;
    }

    static void revoke() { current = null; }
    private Grant require(Uri uri) {
        Grant grant = current;
        if (grant == null || !grant.uri.equals(uri)) throw new SecurityException("Vault locked");
        return grant;
    }

    @Override public Cursor query(Uri uri, String[] projection, String where, String[] args, String order) {
        Grant g = require(uri);
        if (projection == null) projection = new String[]{OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE};
        MatrixCursor result = new MatrixCursor(projection);
        MatrixCursor.RowBuilder row = result.newRow();
        for (String column : projection) {
            if (OpenableColumns.DISPLAY_NAME.equals(column)) row.add(g.name);
            else if (OpenableColumns.SIZE.equals(column)) row.add(g.size);
            else row.add(null);
        }
        return result;
    }

    @Override public String getType(Uri uri) {
        String name = require(uri).name;
        String mime = MimeTypeMap.getSingleton().getMimeTypeFromExtension(
                name.substring(name.lastIndexOf('.')+1).toLowerCase(Locale.ROOT));
        return mime == null ? "application/octet-stream" : mime;
    }

    @Override public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        if (!mode.equals("r")) throw new FileNotFoundException();
        Grant grant = require(uri);
        try {
            return getContext().getSystemService(StorageManager.class).openProxyFileDescriptor(
                    ParcelFileDescriptor.MODE_READ_ONLY, new ProxyFileDescriptorCallback() {
                private byte[] block;
                private long start = -1;
                @Override public long onGetSize() { return grant.size; }
                @Override public int onRead(long offset, int size, byte[] output) throws ErrnoException {
                    if (grant != current) throw new ErrnoException("read", OsConstants.EACCES);
                    if (offset >= grant.size) return 0;
                    try {
                        if (start < 0 || offset < start || offset >= start + block.length) {
                            long base = offset / 4194304 * 4194304;
                            block = grant.bridge.callAttr("read", grant.token, grant.id, base, 4194304)
                                    .toJava(byte[].class);
                            start = base;
                        }
                        int count = Math.min(size, block.length - (int)(offset - start));
                        System.arraycopy(block, (int)(offset - start), output, 0, count);
                        return count;
                    } catch (RuntimeException error) {
                        throw new ErrnoException("read", OsConstants.EIO);
                    }
                }
                @Override public void onRelease() { block = null; }
            }, handler);
        } catch (IOException e) { throw new FileNotFoundException(); }
    }

    @Override public Uri insert(Uri uri, ContentValues values) { throw new UnsupportedOperationException(); }
    @Override public int delete(Uri uri, String where, String[] args) { throw new UnsupportedOperationException(); }
    @Override public int update(Uri uri, ContentValues values, String where, String[] args) { throw new UnsupportedOperationException(); }
}
