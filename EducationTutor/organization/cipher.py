from cryptography.fernet import Fernet
import base64
from django.conf import settings

def do_encode(data: str) -> str:
    """Encodes the chatroom_id into a secure token."""
    cipher = Fernet(settings.INAPP_ENCODE_SECRET_KEY.encode())
    return cipher.encrypt(data.encode()).decode()

def decode_token(token: str) -> str:
    """Decodes the token to extract chatroom_id."""
    cipher = Fernet(settings.INAPP_ENCODE_SECRET_KEY.encode())
    return cipher.decrypt(token.encode()).decode()

# ----TEST USE CASE----
# do_enc = do_encode(email="alpharun143@gmail.com")
# print(do_enc)
#
# if do_enc:
#     do_dec = decode_token(do_enc)
#     print(do_dec)

# ------Code to create private key at initial-----
# key = Fernet.generate_key()
# print(key.decode())