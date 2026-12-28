# ABOUTME: Keeps the key pasted into Export Face Down in the operating system's password store.
# ABOUTME: The add-in has its own entry per MCP port and never reads PrusaSlicer's own credentials.
import ctypes
import sys


def saved_key(port, new_key=None):
    """Read the key, or write a replacement after a successful import."""
    service = f'STLOrientExport.PrusaSlicer.{port}'
    if sys.platform == 'darwin':
        return _mac_key(service.encode(), new_key)
    if sys.platform == 'win32':
        return _windows_key(service, new_key)
    raise OSError('No system password store')


def _mac_key(service, new_key):
    security = ctypes.CDLL('/System/Library/Frameworks/Security.framework/Security')
    foundation = ctypes.CDLL('/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation')
    account = b'api_key'
    lookup = (None, len(service), service, len(account), account)
    size, data, item = ctypes.c_uint32(), ctypes.c_void_p(), ctypes.c_void_p()
    status = security.SecKeychainFindGenericPassword(
        *lookup, ctypes.byref(size), ctypes.byref(data), ctypes.byref(item))
    if status == -25300:  # errSecItemNotFound
        if new_key is None:
            return ''
        value = new_key.encode()
        status = security.SecKeychainAddGenericPassword(*lookup, len(value), value, None)
    elif status == 0:
        try:
            if new_key is None:
                return ctypes.string_at(data, size.value).decode()
            value = new_key.encode()
            status = security.SecKeychainItemModifyAttributesAndData(item, None, len(value), value)
        finally:
            security.SecKeychainItemFreeContent(None, data)
            foundation.CFRelease(item)
    if status:
        raise OSError(status, 'Keychain')


def _windows_key(service, new_key):
    from ctypes import wintypes

    class Credential(ctypes.Structure):
        _fields_ = [('Flags', wintypes.DWORD), ('Type', wintypes.DWORD),
                    ('TargetName', wintypes.LPWSTR), ('Comment', wintypes.LPWSTR),
                    ('LastWritten', wintypes.FILETIME), ('CredentialBlobSize', wintypes.DWORD),
                    ('CredentialBlob', ctypes.c_void_p), ('Persist', wintypes.DWORD),
                    ('AttributeCount', wintypes.DWORD), ('Attributes', ctypes.c_void_p),
                    ('TargetAlias', wintypes.LPWSTR), ('UserName', wintypes.LPWSTR)]

    api = ctypes.WinDLL('Advapi32', use_last_error=True)
    generic, local_machine = 1, 2  # CRED_TYPE_GENERIC and CRED_PERSIST_LOCAL_MACHINE
    if new_key is not None:
        value = new_key.encode('utf-16-le')
        record = Credential(Type=generic, TargetName=service, UserName='api_key', Persist=local_machine,
                            CredentialBlobSize=len(value), CredentialBlob=ctypes.cast(value, ctypes.c_void_p))
        if not api.CredWriteW(ctypes.byref(record), 0):
            raise ctypes.WinError(ctypes.get_last_error())
        return

    pointer = ctypes.POINTER(Credential)()
    if not api.CredReadW(service, generic, 0, ctypes.byref(pointer)):
        error = ctypes.get_last_error()
        if error == 1168:  # ERROR_NOT_FOUND
            return ''
        raise ctypes.WinError(error)
    try:
        record = pointer.contents
        return ctypes.string_at(record.CredentialBlob, record.CredentialBlobSize).decode('utf-16-le')
    finally:
        api.CredFree(pointer)
