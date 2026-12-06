package horizon

import (
	"context"
	"net/http"
	"net/http/httptest"
	"testing"
)

func serveBody(t *testing.T, body string) *Client {
	t.Helper()
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		_, _ = w.Write([]byte(body))
	}))
	t.Cleanup(srv.Close)
	return &Client{URL: srv.URL, MaxRetries: -1}
}

func TestElderLedgerIsReadFromTheRoot(t *testing.T) {
	// The value the public server reported on 2026-12-06.
	got, _, err := serveBody(t, `{"history_elder_ledger": 59553361}`).ElderLedger(context.Background())
	if err != nil || got != 59553361 {
		t.Fatalf("got %d, %v", got, err)
	}
}

func TestMissingElderLedgerIsAnErrorNotZero(t *testing.T) {
	// Zero would read as "history goes back to genesis".
	if _, _, err := serveBody(t, `{}`).ElderLedger(context.Background()); err == nil {
		t.Fatal("a root without history_elder_ledger was accepted")
	}
}
