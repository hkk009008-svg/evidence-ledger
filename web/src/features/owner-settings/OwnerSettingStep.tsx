import type { OwnerSettingField } from "../../domain/owner-settings-wire";
import type { OwnerSettingInput } from "../../app/AppController";
import { OWNER_SETTING_COPY } from "./copy";

export interface OwnerSettingStepProps {
  readonly field: OwnerSettingField;
  readonly canMutate: boolean;
  readonly busy: boolean;
  readonly value: string;
  readonly onValueChange: (value: string) => void;
  readonly onSave: (input: OwnerSettingInput) => Promise<void>;
  readonly onLater: () => void;
}

export function OwnerSettingStep({ field, canMutate, busy, value, onValueChange, onSave, onLater }: OwnerSettingStepProps) {
  const copy = OWNER_SETTING_COPY[field.code];
  const disabled = !canMutate || busy;
  return (
    <section aria-labelledby="next-owner-setting">
      <h2 id="next-owner-setting">다음 필요 정보</h2>
      <p>{copy.help}</p>
      <label htmlFor={`owner-setting-${field.code}`}>{copy.label}</label>
      <div>
        <input
          id={`owner-setting-${field.code}`}
          name={field.code}
          type="text"
          inputMode={copy.unit === "KRW" ? "numeric" : "decimal"}
          autoComplete="off"
          autoFocus
          value={value}
          onChange={(event) => onValueChange(event.currentTarget.value)}
          disabled={disabled}
        />
        <span>{copy.unit}</span>
      </div>
      <button
        type="button"
        disabled={disabled || value.length === 0}
        onClick={() => void onSave({ field_code: field.code, state: "value", value })}
      >
        저장하고 다음
      </button>
      <button type="button" disabled={busy} onClick={onLater}>나중에</button>
      <button
        type="button"
        disabled={disabled}
        onClick={() => void onSave({ field_code: field.code, state: "unknown", value: null })}
      >
        아직 모름
      </button>
    </section>
  );
}
