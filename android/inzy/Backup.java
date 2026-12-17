package org.chromium.chrome.browser.inzy;

import java.nio.ByteBuffer;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.PBEKeySpec;
import javax.crypto.spec.SecretKeySpec;

/** INZ1 | 16-byte salt | 12-byte nonce | ciphertext | 16-byte GCM tag. */
final class Backup {
    static final int LIMIT = 4 * 1024 * 1024;
    private static final int MAGIC = 0x494e5a31;

    static byte[] crypt(boolean save, char[] password, byte[] input) throws GeneralSecurityException {
        byte[] salt = new byte[16], nonce = new byte[12];
        byte[] key = null;
        PBEKeySpec spec = null;
        try {
            if (input.length > LIMIT + (save ? 0 : 48) || (!save && input.length < 48)
                    || password.length < 10) throw new GeneralSecurityException("Invalid backup or password");
            ByteBuffer header = ByteBuffer.allocate(32);
            if (save) {
                SecureRandom rng = new SecureRandom();
                rng.nextBytes(salt);
                rng.nextBytes(nonce);
                header.putInt(MAGIC).put(salt).put(nonce);
            } else {
                header.put(input, 0, 32).flip();
                if (header.getInt() != MAGIC) throw new GeneralSecurityException("Unknown format");
                header.get(salt).get(nonce);
            }
            spec = new PBEKeySpec(password, salt, 600000, 256);
            key = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(spec).getEncoded();
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(save ? Cipher.ENCRYPT_MODE : Cipher.DECRYPT_MODE,
                    new SecretKeySpec(key, "AES"), new GCMParameterSpec(128, nonce));
            cipher.updateAAD(header.array());
            if (!save) return cipher.doFinal(input, 32, input.length - 32);
            return ByteBuffer.allocate(48 + input.length).put(header.array()).put(cipher.doFinal(input)).array();
        } finally {
            Arrays.fill(password, '\0');
            if (key != null) Arrays.fill(key, (byte) 0);
            if (spec != null) spec.clearPassword();
        }
    }
}
