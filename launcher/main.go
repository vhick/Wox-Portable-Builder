// SPDX-License-Identifier: GPL-3.0-only
// Windows launcher for the optional PortableApps package. The patched Wox owns storage.
package main

import (
    "os"
    "os/exec"
    "path/filepath"
    "syscall"
    "unsafe"
)

func fail(message string) {
    p, _ := syscall.UTF16PtrFromString(message)
    t, _ := syscall.UTF16PtrFromString("Wox Portable")
    syscall.NewLazyDLL("user32.dll").NewProc("MessageBoxW").Call(0, uintptr(unsafe.Pointer(p)), uintptr(unsafe.Pointer(t)), 0x10)
    os.Exit(1)
}
func main() {
    self, err := os.Executable(); if err != nil { fail(err.Error()) }
    root := filepath.Dir(self)
    binary := filepath.Join(root, "App", "Wox", "Wox.exe")
    if st, err := os.Stat(binary); err != nil || !st.Mode().IsRegular() { fail("Missing App/Wox/Wox.exe. Re-extract the package.") }
    if err := os.MkdirAll(filepath.Join(root,"Data","User"), 0700); err != nil { fail(err.Error()) }
    cmd := exec.Command(binary, os.Args[1:]...)
    cmd.Dir = filepath.Dir(binary)
    if err := cmd.Run(); err != nil { fail(err.Error()) }
    // Wox may detach its native supervisor. No harvesting or cleanup depends on this process.
}
