// Run JavaScript task for a workflow with a *Problem trigger*.
// Turns the triggering problem into a compact ticket payload that a following
// task (Jira, ServiceNow or an HTTP request) can use via
//   {{ result("problem_to_ticket").title }}  etc.
//
// The problem record uses Semantic Dictionary field names (Module 11):
// event.name, display_id, event.category, event.status, smartscape.affected_entities ...
import { execution } from '@dynatrace-sdk/automation-utils';

const PRIORITY = {
  AVAILABILITY: 'P1',
  ERROR: 'P2',
  SLOWDOWN: 'P3',
  RESOURCE_CONTENTION: 'P3',
  CUSTOM_ALERT: 'P3',
  MONITORING_UNAVAILABLE: 'P4',
  INFO: 'P5',
};

export default async function ({ executionId }) {
  const ex = await execution(executionId);
  const problem = ex.params?.event ?? {};

  const category = problem['event.category'] ?? 'UNKNOWN';
  const affected = problem['smartscape.affected_entities'] ?? problem['affected_entity_ids'] ?? [];

  return {
    title: `[${problem.display_id ?? 'P-?'}] ${problem['event.name'] ?? 'Dynatrace problem'}`,
    priority: PRIORITY[category] ?? 'P3',
    category,
    status: problem['event.status'],
    affectedCount: Array.isArray(affected) ? affected.length : 0,
    // Never return secrets from a task: results are stored and visible to readers of the execution.
  };
}
