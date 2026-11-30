export function ErrorList({ messages }) {
  if (!messages?.length) return null;
  return (
    <div className="notice error" role="alert">
      {messages.map((message, i) => (
        <p key={i}>{message}</p>
      ))}
    </div>
  );
}