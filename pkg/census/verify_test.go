package census

import (
	"errors"
	"os"
	"path/filepath"
	"testing"
	"time"

	"github.com/Use-Gauge/Gauge-core/pkg/horizon"
	"github.com/shopspring/decimal"
)

func writeSmallRun(t *testing.T) string {
	t.Helper()
	dir := filepath.Join(t.TempDir(), "run")
	w, err := NewWriter(dir)
	if err != nil {
		t.Fatal(err)
	}
	pool := horizon.Pool{ID: "p1", TotalShares: decimal.RequireFromString("1.5")}
	if err := w.WritePools([]horizon.Pool{pool, pool}); err != nil {
		t.Fatal(err)
	}
	now := time.Now().UTC()
	if err := w.Close(Manifest{Tool: "test", StartedAt: now, FinishedAt: now, Pools: 2}); err != nil {
		t.Fatal(err)
	}
	return dir
}

func TestVerifyAcceptsAnUntouchedRun(t *testing.T) {
	if err := Verify(writeSmallRun(t)); err != nil {
		t.Fatal(err)
	}
}

func TestVerifyRejectsATruncatedFile(t *testing.T) {
	dir := writeSmallRun(t)
	p := filepath.Join(dir, "pools.jsonl")
	b, _ := os.ReadFile(p)
	// Drop the last row: the tail removal the threat model names as T-G7.
	cut := b[:len(b)-1]
	for i := len(cut) - 1; i >= 0; i-- {
		if cut[i] == '\n' {
			cut = cut[:i+1]
			break
		}
	}
	if err := os.WriteFile(p, cut, 0o644); err != nil {
		t.Fatal(err)
	}
	if err := Verify(dir); err == nil {
		t.Fatal("a truncated pools.jsonl verified")
	}
}

func TestVerifyRejectsAnEditedFileOfTheSameLength(t *testing.T) {
	dir := writeSmallRun(t)
	p := filepath.Join(dir, "pools.jsonl")
	b, _ := os.ReadFile(p)
	b[2] ^= 0x01
	if err := os.WriteFile(p, b, 0o644); err != nil {
		t.Fatal(err)
	}
	if err := Verify(dir); err == nil {
		t.Fatal("an edited pools.jsonl verified")
	}
}

func TestVerifyRejectsAnUnlistedDataFile(t *testing.T) {
	dir := writeSmallRun(t)
	if err := os.WriteFile(filepath.Join(dir, "extra.jsonl"), []byte("{}\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := Verify(dir); err == nil {
		t.Fatal("an unlisted file verified")
	}
}

func TestVerifyReportsAnOldManifestAsUnhashedNotValid(t *testing.T) {
	// A manifest from before hashes existed. Written here rather than read from
	// data/runs, which is git-ignored and absent from a clean clone.
	dir := t.TempDir()
	if err := os.WriteFile(filepath.Join(dir, "manifest.json"), []byte(`{"tool":"old"}`), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := Verify(dir); !errors.Is(err, ErrUnhashed) {
		t.Fatalf("want ErrUnhashed, got %v", err)
	}
}
