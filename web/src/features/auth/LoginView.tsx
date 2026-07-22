import { useState, type FormEvent } from "react";

import { StandaloneShell } from "../../app/AppShell";

export interface LoginViewProps {
  onLogin(email: string, password: string): Promise<void>;
  busy: boolean;
  message: string | null;
}

export function LoginView({ onLogin, busy, message }: LoginViewProps) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await onLogin(email, password);
  }

  return (
    <StandaloneShell>
      <section className="login-card" aria-labelledby="owner-login-title">
      <div className="page-header">
        <p className="eyebrow">Mac teaching beta</p>
        <h1 id="owner-login-title">소유자 로그인</h1>
        <p>필요 정보를 확인하고 판매 판단을 이어가세요.</p>
      </div>
      <form className="form-stack" onSubmit={submit}>
        <label>
          이메일
          <input type="email" autoComplete="username" value={email} onChange={(event) => setEmail(event.currentTarget.value)} required />
        </label>
        <label>
          비밀번호
          <input type={showPassword ? "text" : "password"} autoComplete="current-password" value={password} onChange={(event) => setPassword(event.currentTarget.value)} required />
        </label>
        <button className="button-ghost password-toggle" type="button" onClick={() => setShowPassword((value) => !value)}>
          {showPassword ? "비밀번호 숨기기" : "비밀번호 표시"}
        </button>
        <button className="button-primary" type="submit" disabled={busy}>로그인</button>
      </form>
      {message === null ? null : <p className="notice notice--error" role="alert">{message}</p>}
      </section>
    </StandaloneShell>
  );
}
