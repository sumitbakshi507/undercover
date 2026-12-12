import type { Step } from "./api";

const KIND_LABELS: Record<string, string> = {
  tool_call: "Called",
  tool_result: "Got back",
  answer: "Said",
};

export function Steps({ steps }: Readonly<{ steps: Step[] | undefined }>) {
  return (
    <section className="panel">
      <h2>What the agent did</h2>
      {steps?.length ? (
        <ol className="steps" aria-label="Agent steps">
          {steps.map((step) => (
            <li key={step.step_id}>
              <span className="step-kind">
                {KIND_LABELS[step.kind] ?? step.kind}
              </span>
              <span className={step.kind === "answer" ? undefined : "mono"}>
                {step.text}
              </span>
            </li>
          ))}
        </ol>
      ) : (
        <p className="muted">No steps yet.</p>
      )}
    </section>
  );
}
