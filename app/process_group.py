"""Windows job object: stop the worker, FFmpeg and download helpers together."""
import ctypes as c
from ctypes import wintypes as w
import uuid

kernel = c.WinDLL('kernel32', use_last_error=True)
kernel.CreateJobObjectW.argtypes = [w.LPVOID, w.LPCWSTR]
kernel.CreateJobObjectW.restype = w.HANDLE
kernel.OpenJobObjectW.argtypes = [w.DWORD, w.BOOL, w.LPCWSTR]
kernel.OpenJobObjectW.restype = w.HANDLE
kernel.SetInformationJobObject.argtypes = [w.HANDLE, c.c_int, w.LPVOID, w.DWORD]
kernel.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
kernel.TerminateJobObject.argtypes = [w.HANDLE, w.UINT]
kernel.GetCurrentProcess.restype = w.HANDLE
kernel.CloseHandle.argtypes = [w.HANDLE]


class Limits(c.Structure):
    _fields_ = [('per_process', c.c_int64), ('per_job', c.c_int64), ('flags', w.DWORD),
                ('min_ws', c.c_size_t), ('max_ws', c.c_size_t), ('active', w.DWORD),
                ('affinity', c.c_size_t), ('priority', w.DWORD), ('scheduling', w.DWORD)]


class Extended(c.Structure):
    _fields_ = [('basic', Limits), ('io_counters', c.c_uint64 * 6), ('memory', c.c_size_t * 4)]


class ProcessGroup:
    def __init__(self):
        self.name = 'Local\\AllInOne-' + uuid.uuid4().hex
        self.handle = kernel.CreateJobObjectW(None, self.name)
        if not self.handle:
            raise c.WinError(c.get_last_error())
        info = Extended()
        info.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not kernel.SetInformationJobObject(self.handle, 9, c.byref(info), c.sizeof(info)):
            code = c.get_last_error()
            self.close()
            raise c.WinError(code)

    def close(self):
        if self.handle:
            kernel.CloseHandle(self.handle)
            self.handle = None

    def cancel(self):
        if self.handle:
            kernel.TerminateJobObject(self.handle, 1)
            self.close()


def join(name):
    handle = kernel.OpenJobObjectW(1, False, name)  # JOB_OBJECT_ASSIGN_PROCESS
    if not handle:
        raise c.WinError(c.get_last_error())
    try:
        if not kernel.AssignProcessToJobObject(handle, kernel.GetCurrentProcess()):
            raise c.WinError(c.get_last_error())
    finally:
        kernel.CloseHandle(handle)
