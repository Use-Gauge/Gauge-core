package horizon

import (
	"context"
	"fmt"
)

// ElderLedger returns the oldest ledger this Horizon still holds history for.
//
// It moves forward over time, so it has to be read for each run and recorded
// with it: a constant measured once silently turns into a wrong statement about
// which positions can still have an entry cost.
func (c *Client) ElderLedger(ctx context.Context) (ledger, requests int, err error) {
	var root struct {
		Elder int `json:"history_elder_ledger"`
	}
	requests, err = c.getJSON(ctx, c.baseURL()+"/", &root)
	if err != nil {
		return 0, requests, err
	}
	if root.Elder <= 0 {
		return 0, requests, fmt.Errorf("horizon: root response has no history_elder_ledger")
	}
	return root.Elder, requests, nil
}
