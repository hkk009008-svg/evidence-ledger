import { useState, type FormEvent } from "react";

export interface LoginViewProps {
  onLogin(email: string, password: string): Promise<void>;
  busy: boolean;
  message: string | null;
}

export function LoginView({ onLogin, busy, message }: LoginViewProps) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await onLogin(email, password);
  }

  return (
    <main>
      <h1>소유자 로그인</h1>
      <form onSubmit={submit}>
        <label>
          이메일
          <input type="email" autoComplete="username" value={email} onChange={(event) => setEmail(event.currentTarget.value)} required />
        </label>
        <label>
          비밀번호
          <input type="password" autoComplete="current-password" value={password} onChange={(event) => setPassword(event.currentTarget.value)} required />
        </label>
        <button type="submit" disabled={busy}>로그인</button>
      </form>
      {message === null ? null : <p role="alert">{message}</p>}
    </main>
  );
}
