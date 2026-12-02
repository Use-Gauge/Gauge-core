package census

import (
	"bufio"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"sort"
)

// ErrUnhashed means a run's manifest predates content hashes. It is not a
// failure of the data, but it is not a verification either, and callers must
// not treat it as one.
var ErrUnhashed = errors.New("census: manifest carries no file hashes")

// hashRunFiles hashes every *.jsonl file in dir.
func hashRunFiles(dir string) (map[string]FileInfo, error) {
	paths, err := filepath.Glob(filepath.Join(dir, "*.jsonl"))
	if err != nil {
		return nil, err
	}
	out := make(map[string]FileInfo, len(paths))
	for _, p := range paths {
		fi, err := hashFile(p)
		if err != nil {
			return nil, fmt.Errorf("census: hash %s: %w", filepath.Base(p), err)
		}
		out[filepath.Base(p)] = fi
	}
	return out, nil
}

func hashFile(path string) (FileInfo, error) {
	f, err := os.Open(path)
	if err != nil {
		return FileInfo{}, err
	}
	defer f.Close()
	h := sha256.New()
	r := bufio.NewReader(io.TeeReader(f, h))
	rows := 0
	for {
		_, err := r.ReadBytes('\n')
		if err == io.EOF {
			break
		}
		if err != nil {
			return FileInfo{}, err
		}
		rows++
	}
	return FileInfo{SHA256: hex.EncodeToString(h.Sum(nil)), Rows: rows}, nil
}

// Verify checks a finished run against the hashes in its manifest. It fails if
// a listed file is missing, changed or has a different row count, and if a
// data file exists that the manifest does not list.
func Verify(dir string) error {
	raw, err := os.ReadFile(filepath.Join(dir, "manifest.json"))
	if err != nil {
		return fmt.Errorf("census: read manifest: %w", err)
	}
	var m Manifest
	if err := json.Unmarshal(raw, &m); err != nil {
		return fmt.Errorf("census: parse manifest: %w", err)
	}
	if len(m.Files) == 0 {
		return ErrUnhashed
	}
	got, err := hashRunFiles(dir)
	if err != nil {
		return err
	}
	names := make([]string, 0, len(m.Files))
	for n := range m.Files {
		names = append(names, n)
	}
	sort.Strings(names)
	for _, n := range names {
		g, ok := got[n]
		if !ok {
			return fmt.Errorf("census: %s is listed in the manifest but missing", n)
		}
		if g != m.Files[n] {
			return fmt.Errorf("census: %s differs from the manifest (have sha256 %s, %d rows; manifest has %s, %d rows)",
				n, g.SHA256, g.Rows, m.Files[n].SHA256, m.Files[n].Rows)
		}
	}
	for n := range got {
		if _, ok := m.Files[n]; !ok {
			return fmt.Errorf("census: %s exists but is not in the manifest", n)
		}
	}
	return nil
}
