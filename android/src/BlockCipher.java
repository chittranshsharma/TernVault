package app.ternvault.viewer;

import java.security.GeneralSecurityException;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

/** Android provider for the shared TV01 block and catalog format. */
public final class BlockCipher {
    private final SecretKeySpec key;
    public BlockCipher(byte[] raw) { key = new SecretKeySpec(raw, "AES"); }

    private byte[] apply(int mode, byte[] nonce, byte[] data, byte[] aad)
            throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(mode, key, new GCMParameterSpec(128, nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(data);
    }

    public byte[] seal(byte[] nonce, byte[] data, byte[] aad) throws GeneralSecurityException {
        return apply(Cipher.ENCRYPT_MODE, nonce, data, aad);
    }

    public byte[] open(byte[] nonce, byte[] data, byte[] aad) throws GeneralSecurityException {
        return apply(Cipher.DECRYPT_MODE, nonce, data, aad);
    }
}
