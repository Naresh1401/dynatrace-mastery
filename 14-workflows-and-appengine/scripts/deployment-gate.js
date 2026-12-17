// Run JavaScript task: a simple release gate for TrailKart checkout.
// Call this workflow on demand from CI (an API call can always trigger a live
// workflow) after a deployment, and fail the pipeline if `pass` is false.
// For anything beyond one or two checks, use Site Reliability Guardian (Module 13).
import { queryExecutionClient } from '@dynatrace-sdk/client-query';

const MAX_ERROR_RATE_PCT = 1.0;

async function runQuery(query) {
  let state = await queryExecutionClient.queryExecute({
    body: { query, requestTimeoutMilliseconds: 30000 },
  });
  const requestToken = state.requestToken; // only the execute response carries it
  while (state.state !== 'SUCCEEDED') {
    if (['FAILED', 'CANCELLED', 'RESULT_GONE'].includes(state.state)) {
      throw new Error(`query ended in state ${state.state}`);
    }
    state = await queryExecutionClient.queryPoll({ requestToken, requestTimeoutMilliseconds: 10000 });
  }
  return state.result.records;
}

export default async function () {
  const [row] = await runQuery(`
    fetch spans, from: -15m
    | filter service.name == "checkout" and span.kind == "server"
    | summarize total = count(), failed = countIf(span.status_code == "error")
  `);
  const total = Number(row?.total ?? 0);
  const failed = Number(row?.failed ?? 0);
  const errorRatePct = total === 0 ? 0 : (100 * failed) / total;

  return {
    pass: total > 0 && errorRatePct <= MAX_ERROR_RATE_PCT,
    total,
    failed,
    errorRatePct: Math.round(errorRatePct * 100) / 100,
    reason: total === 0 ? 'no traffic in the window: cannot judge the release' : undefined,
  };
}
