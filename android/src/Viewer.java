package app.ternvault.viewer;

import android.app.Activity;
import android.content.Intent;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.hardware.biometrics.*;
import android.os.*;
import android.security.keystore.*;
import android.text.InputType;
import android.view.*;
import android.widget.*;
import android.util.Base64;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.Arrays;
import java.util.concurrent.*;
import javax.crypto.*;
import javax.crypto.spec.*;

public final class Viewer extends Activity {
    private static final int PICK = 1, SAVE = 2, NAVY = 0xff112d53;
    private static final String ALIAS = "ternvault-document";
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private LinearLayout page;
    private TextView status;
    private byte[] envelope, document, fileKey;
    private String name;
    private boolean saving;
    private int epoch;
    private CancellationSignal challenge;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(NAVY);
        getWindow().setNavigationBarColor(getColor(R.color.surface));
        landing();
    }

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }

    private <T extends View> T place(T view, int height, int top) {
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, height);
        params.topMargin = dp(top);
        page.addView(view, params);
        return view;
    }

    private TextView text(String value, int size, boolean strong) {
        TextView label = place(new TextView(this), -2, 14);
        label.setText(value);
        label.setTextColor(getColor(strong ? R.color.heading : R.color.body));
        label.setTextSize(size);
        label.setLineSpacing(0, 1.12f);
        if (strong) label.setTypeface(Typeface.DEFAULT_BOLD);
        return label;
    }

    private Button action(String title, boolean primary, Runnable work) {
        Button b = place(new Button(this), -2, 14);
        b.setMinHeight(dp(52));
        b.setText(title);
        b.setAllCaps(false);
        b.setTextSize(16);
        b.setTextColor(getColor(primary ? R.color.onAction : R.color.action));
        GradientDrawable shape = new GradientDrawable();
        shape.setColor(getColor(primary ? R.color.action : R.color.secondary));
        shape.setCornerRadius(dp(16));
        b.setBackground(shape);
        b.setOnClickListener(v -> work.run());
        return b;
    }

    private void screen(String heading) {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(NAVY);
        root.setOnApplyWindowInsetsListener((v,insets) -> {
            Insets pad = insets.getInsets(WindowInsets.Type.systemBars() |
                WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
            v.setPadding(pad.left, pad.top, pad.right, pad.bottom);
            return insets;
        });
        TextView bar = new TextView(this);
        bar.setText("  Ternvault");
        bar.setTextSize(22);
        bar.setTypeface(Typeface.DEFAULT_BOLD);
        bar.setTextColor(Color.WHITE);
        bar.setCompoundDrawablesWithIntrinsicBounds(R.drawable.tern,0,0,0);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        bar.setPadding(dp(12),0,0,0);
        root.addView(bar,-1,dp(72));
        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(getColor(R.color.surface));
        page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        int side = Math.max(dp(24),(getResources().getDisplayMetrics().widthPixels-dp(520))/2);
        page.setPadding(side,dp(12),side,dp(40));
        scroll.addView(page);
        root.addView(scroll,-1,-1);
        setContentView(root);
        text(heading,27,true);
    }

    private void landing() {
        clear();
        envelope = null;
        screen("Open an encrypted file");
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_SECURE);
        ImageView image = place(new ImageView(this), -2, 22);
        image.setImageResource(R.drawable.coast);
        image.setAdjustViewBounds(true);
        text("On your computer, select a file in Ternvault and choose Send to Android. Transfer the .tern file to this phone.",16,false);
        action("Choose a .tern file",true,() -> {
            Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE);
            startActivityForResult(i,PICK);
        });
        action("Try the offline sample",false,() -> {
            try { load(getAssets().open("example.tern"),true); }
            catch (Exception e) { status.setText("Could not open the sample."); }
        });
        status = text("Works offline. Only the file you choose is opened.",14,false);
    }

    private void load(InputStream input, boolean sample) throws Exception {
        try (InputStream in = input; ByteArrayOutputStream buffer = new ByteArrayOutputStream()) {
            byte[] part = new byte[65536];
            int n;
            while ((n = in.read(part)) != -1) {
                if (buffer.size()+n > 32*1024*1024+512) throw new IOException();
                buffer.write(part,0,n);
            }
            envelope = buffer.toByteArray();
        }
        if (envelope.length < 52 || !new String(envelope,0,6,StandardCharsets.US_ASCII).equals("TERN01"))
            throw new IOException();
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        screen("Unlock file");
        text(sample ? "Sample passphrase: coastal-demo-2026" :
            "Enter the transfer passphrase you chose when exporting this file.",16,false);
        EditText pass = place(new EditText(this),-2,18);
        pass.setHint("Transfer passphrase");
        pass.setMinHeight(dp(52));
        pass.setSingleLine(true);
        pass.setSaveEnabled(false);
        pass.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        if (sample) pass.setText("coastal-demo-2026");
        action("Unlock",true,() -> {
            final char[] chars = pass.getText().toString().toCharArray();
            pass.setText("");
            final byte[] data = envelope;
            final int job = ++epoch;
            status.setText("Checking file…");
            worker.execute(() -> {
                try {
                    PBEKeySpec spec = new PBEKeySpec(chars,Arrays.copyOfRange(data,6,22),600000,256);
                    byte[] key = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(spec).getEncoded();
                    spec.clearPassword();
                    runOnUiThread(() -> { if (job==epoch) reveal(key); });
                } catch (Exception e) {
                    runOnUiThread(() -> { if(job==epoch) status.setText("Could not unlock this file."); });
                } finally { Arrays.fill(chars,'\0'); }
            });
        });
        if (getPreferences(0).contains(token())) action("Use biometrics",false,() -> biometric(false));
        action("Choose another file",false,this::landing);
        status = text("",14,false);
    }

    private void reveal(byte[] key) {
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE,new SecretKeySpec(key,"AES"),new GCMParameterSpec(128,envelope,22,12));
            cipher.updateAAD(envelope,0,22);
            byte[] plain = cipher.doFinal(envelope,34,envelope.length-34);
            int i=0;
            while(i<plain.length && plain[i]!=0) i++;
            if (i<1 || i>240 || i>=plain.length) throw new IOException();
            name = new String(plain,0,i,StandardCharsets.UTF_8);
            if (name.contains("/") || name.contains("\\") || name.equals("..")) throw new IOException();
            document=Arrays.copyOfRange(plain,i+1,plain.length);
            Arrays.fill(plain,(byte)0);
            fileKey=key;
            screen(name);
            text("Verified · "+document.length+" bytes",14,false);
            if(name.matches("(?i).*\\.(txt|md|csv)$"))
                text(new String(document,0,Math.min(8192,document.length),StandardCharsets.UTF_8),16,false);
            if(name.matches("(?i).*\\.(png|jpg|jpeg|webp)$")) {
                BitmapFactory.Options bounds=new BitmapFactory.Options();
                bounds.inJustDecodeBounds=true;
                BitmapFactory.decodeByteArray(document,0,document.length,bounds);
                if(bounds.outWidth>0 && (long)bounds.outWidth*bounds.outHeight<=8000000) {
                    ImageView img=place(new ImageView(this),-2,16);
                    img.setAdjustViewBounds(true);
                    img.setImageBitmap(BitmapFactory.decodeByteArray(document,0,document.length));
                }
            }
            action("Save decrypted copy",true,() -> {
                saving=true;
                startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT)
                    .setType("application/octet-stream").putExtra(Intent.EXTRA_TITLE,name),SAVE);
            });
            if(getSystemService(BiometricManager.class).canAuthenticate(BiometricManager.Authenticators.BIOMETRIC_STRONG)==0) {
                if(!getPreferences(0).contains(token()))
                    action("Enable biometrics for this file",false,() -> biometric(true));
                else action("Forget biometric unlock",false,() -> {
                    getPreferences(0).edit().clear().apply();
                    try { KeyStore ks=store();ks.deleteEntry(ALIAS); } catch(Exception ignored) {}
                    landing();
                });
            }
            action("Lock and close",false,this::landing);
            status=text("Decrypted copies saved outside Ternvault are no longer protected by this app.",14,false);
        } catch(Exception e) {
            Arrays.fill(key,(byte)0);
            status.setText("Could not verify this file. Check the passphrase and try again.");
        }
    }

    private String token() {
        return Base64.encodeToString(envelope,0,22,Base64.NO_WRAP);
    }

    private KeyStore store() throws Exception {
        KeyStore ks=KeyStore.getInstance("AndroidKeyStore");
        ks.load(null);
        return ks;
    }

    private void biometric(boolean enable) {
        try {
            Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");
            byte[] saved;
            if(enable) {
                KeyGenerator gen=KeyGenerator.getInstance("AES","AndroidKeyStore");
                gen.init(new KeyGenParameterSpec.Builder(ALIAS,KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT)
                    .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                    .setUserAuthenticationRequired(true).setUserAuthenticationParameters(0,KeyProperties.AUTH_BIOMETRIC_STRONG)
                    .setInvalidatedByBiometricEnrollment(true).build());
                cipher.init(Cipher.ENCRYPT_MODE,gen.generateKey());
                saved=null;
            } else {
                saved=Base64.decode(getPreferences(0).getString(token(),""),Base64.NO_WRAP);
                cipher.init(Cipher.DECRYPT_MODE,store().getKey(ALIAS,null),new GCMParameterSpec(128,saved,0,12));
            }
            final int job=++epoch;
            challenge=new CancellationSignal();
            BiometricPrompt prompt=new BiometricPrompt.Builder(this).setTitle(enable?"Remember this file":"Unlock file")
                .setSubtitle(enable?"Replaces the previous biometric shortcut.":"Authenticate with this device.")
                .setAllowedAuthenticators(BiometricManager.Authenticators.BIOMETRIC_STRONG)
                .setNegativeButton("Cancel",getMainExecutor(),(d,w)->{}).build();
            prompt.authenticate(new BiometricPrompt.CryptoObject(cipher),challenge,getMainExecutor(),
                new BiometricPrompt.AuthenticationCallback(){
                    @Override public void onAuthenticationSucceeded(BiometricPrompt.AuthenticationResult result){
                        if(job!=epoch)return;
                        try {
                            Cipher c=result.getCryptoObject().getCipher();
                            c.updateAAD(envelope,0,22);
                            if(enable){
                                byte[] encrypted=c.doFinal(fileKey);
                                ByteArrayOutputStream bytes=new ByteArrayOutputStream();
                                bytes.write(c.getIV());
                                bytes.write(encrypted);
                                getPreferences(0).edit().clear().putString(token(),Base64.encodeToString(bytes.toByteArray(),Base64.NO_WRAP)).apply();
                                status.setText("Biometric shortcut enabled. Keep your transfer passphrase.");
                            } else reveal(c.doFinal(saved,12,saved.length-12));
                        }catch(Exception e){ status.setText("Use your passphrase to unlock."); }
                    }
                });
        } catch(Exception e){ status.setText("Biometrics unavailable. Use the transfer passphrase."); }
    }

    @Override protected void onActivityResult(int request,int code,Intent data) {
        super.onActivityResult(request,code,data);
        saving=false;
        if(code!=RESULT_OK || data==null || data.getData()==null)return;
        try {
            if(request==PICK) load(getContentResolver().openInputStream(data.getData()),false);
            if(request==SAVE && document!=null) {
                try (OutputStream out=getContentResolver().openOutputStream(data.getData())) { out.write(document); }
                status.setText("Decrypted copy saved.");
            }
        } catch(Exception e){ status.setText("Choose a valid .tern file up to 32 MiB or check device storage."); }
    }

    private void clear(){
        ++epoch;
        if(challenge!=null)challenge.cancel();
        if(fileKey!=null) Arrays.fill(fileKey,(byte)0);
        if(document!=null) Arrays.fill(document,(byte)0);
        fileKey=document=null;
        name=null;
    }

    @Override protected void onStop(){
        super.onStop();
        if(!saving && envelope!=null) landing();
    }

    @Override protected void onDestroy(){
        clear();
        worker.shutdownNow();
        super.onDestroy();
    }
}
