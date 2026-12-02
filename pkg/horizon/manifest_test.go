package horizon

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
)

// A recorded fixture is evidence. If its bytes change, a test that passed on
// real data may now be passing on edited data, so the change must be a decision
// (update MANIFEST.json in the same commit) and never a side effect.
func TestFixturesMatchTheirRecordedHashes(t *testing.T) {
	raw, err := os.ReadFile("testdata/MANIFEST.json")
	if err != nil {
		t.Fatal(err)
	}
	var m struct {
		Files map[string]struct {
			SHA256 string `json:"sha256"`
		} `json:"files"`
	}
	if err := json.Unmarshal(raw, &m); err != nil {
		t.Fatal(err)
	}
	entries, _ := filepath.Glob("testdata/*")
	for _, p := range entries {
		name := filepath.Base(p)
		if name == "MANIFEST.json" {
			continue
		}
		want, ok := m.Files[name]
		if !ok {
			t.Errorf("%s is not listed in MANIFEST.json", name)
			continue
		}
		b, err := os.ReadFile(p)
		if err != nil {
			t.Fatal(err)
		}
		sum := sha256.Sum256(b)
		if got := hex.EncodeToString(sum[:]); got != want.SHA256 {
			t.Errorf("%s: sha256 %s, manifest says %s", name, got, want.SHA256)
		}
	}
	if len(m.Files) == 0 {
		t.Fatal("manifest lists no fixtures")
	}
}
