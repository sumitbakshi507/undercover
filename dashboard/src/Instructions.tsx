import { useApi } from "./api";

export function Instructions() {
  const { data } = useApi<{ text: string }>("/api/instructions");
  return (
    <>
      <h1>The agent&apos;s instructions</h1>
      <p className="muted">
        What the UnderCover Agent is told before it works a claim. Read only.
      </p>
      <section className="panel">
        {data ? (
          <pre className="instructions">{data.text}</pre>
        ) : (
          <p>Loading the instructions</p>
        )}
      </section>
    </>
  );
}
