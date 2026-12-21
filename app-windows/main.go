// PC Builder per Windows: apre il configuratore in una finestra sua (Edge o Chrome in modalità app).
// La pagina scarica da sola i prezzi aggiornati da GitHub.
package main

import (
	_ "embed"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"syscall"
)

//go:embed index.html
var pagina []byte

func main() {
	base := os.Getenv("LOCALAPPDATA")
	if base == "" {
		base = os.TempDir()
	}
	dir := filepath.Join(base, "PCBuilder")
	_ = os.MkdirAll(dir, 0o755)
	file := filepath.Join(dir, "index.html")
	if err := os.WriteFile(file, pagina, 0o644); err != nil {
		return
	}
	u := url.URL{Scheme: "file", Path: "/" + filepath.ToSlash(file)}

	browser := []string{
		filepath.Join(os.Getenv("ProgramFiles(x86)"), `Microsoft\Edge\Application\msedge.exe`),
		filepath.Join(os.Getenv("ProgramFiles"), `Microsoft\Edge\Application\msedge.exe`),
		filepath.Join(os.Getenv("ProgramFiles"), `Google\Chrome\Application\chrome.exe`),
		filepath.Join(os.Getenv("ProgramFiles(x86)"), `Google\Chrome\Application\chrome.exe`),
		filepath.Join(base, `Google\Chrome\Application\chrome.exe`),
	}
	for _, b := range browser {
		if _, err := os.Stat(b); err == nil {
			cmd := exec.Command(b,
				"--app="+u.String(),
				"--user-data-dir="+filepath.Join(dir, "profilo"),
				"--window-size=1280,860",
				"--no-first-run", "--no-default-browser-check")
			if cmd.Start() == nil {
				return
			}
		}
	}
	// Nessun Edge/Chrome trovato: apre la pagina con il browser predefinito.
	c := exec.Command("rundll32", "url.dll,FileProtocolHandler", file)
	c.SysProcAttr = &syscall.SysProcAttr{HideWindow: true}
	_ = c.Start()
}
