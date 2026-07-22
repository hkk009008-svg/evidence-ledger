import type { OwnerSettingInput } from "../../app/AppController";
import type { OwnerSettingField, OwnerSettingFieldCode } from "../../domain/owner-settings-wire";
import { dirtyOwnerInputs, type OwnerSettingsEditor, updateEditorField } from "./owner-settings-form";
import { OWNER_SETTING_COPY, type OwnerSettingGroup } from "./copy";

const GROUPS: readonly OwnerSettingGroup[] = ["수수료율", "예산과 위험 한도"];

export function OwnerSettingsForm({ editor, orderedFields, canMutate, busy, onEditorChange, onSave }: {
  readonly editor: OwnerSettingsEditor;
  readonly orderedFields: readonly OwnerSettingField[];
  readonly canMutate: boolean;
  readonly busy: boolean;
  readonly onEditorChange: (editor: OwnerSettingsEditor) => void;
  readonly onSave: (inputs: readonly OwnerSettingInput[]) => Promise<void>;
}) {
  const rows = orderedFields.map((field) => editor[field.code]);
  const completed = rows.filter((row) => row.mode === "value" && row.value !== "").length;
  const unknown = rows.filter((row) => row.mode === "unknown").length;
  const unanswered = rows.length - completed - unknown;
  const dirty = dirtyOwnerInputs(editor, orderedFields);

  function update(code: OwnerSettingFieldCode, change: { readonly mode?: "value" | "unknown"; readonly value?: string }): void {
    onEditorChange(updateEditorField(editor, code, change));
  }

  return (
    <section className="panel owner-settings-form" aria-labelledby="owner-settings-form-title">
      <div className="page-header"><h2 id="owner-settings-form-title">필요 정보 입력</h2><p>열 개 항목을 한 번에 확인하고, 모르는 값은 그대로 표시할 수 있습니다.</p></div>
      <div className="settings-summary" aria-label="입력 요약">
        <span>입력 완료 <strong>{completed}</strong></span><span>아직 모름 <strong>{unknown}</strong></span><span>입력 필요 <strong>{unanswered}</strong></span>
      </div>
      {GROUPS.map((group) => (
        <fieldset className="owner-settings-group" key={group}>
          <legend>{group}</legend>
          <div className="owner-setting-list">
            {orderedFields.filter((field) => OWNER_SETTING_COPY[field.code].group === group).map((field) => {
              const row = editor[field.code];
              const copy = OWNER_SETTING_COPY[field.code];
              const disabled = !canMutate || busy;
              return (
                <div className="owner-setting-row" key={field.code}>
                  <div><label htmlFor={`owner-setting-${field.code}`}>{copy.label}</label><p id={`owner-setting-help-${field.code}`} className="field-help">{copy.help}</p></div>
                  <div className="owner-setting-control">
                    <input id={`owner-setting-${field.code}`} name={field.code} type="text" inputMode={copy.unit === "KRW" ? "numeric" : "decimal"} autoComplete="off" aria-describedby={`owner-setting-help-${field.code} owner-setting-status-${field.code}`} value={row.value} disabled={disabled || row.mode === "unknown"} onChange={(event) => update(field.code, { value: event.currentTarget.value })} />
                    <span className="field-unit">{copy.unit}</span>
                    <label className="unknown-toggle"><input type="checkbox" aria-label={`${copy.label} 아직 모름`} checked={row.mode === "unknown"} disabled={disabled} onChange={(event) => update(field.code, { mode: event.currentTarget.checked ? "unknown" : "value" })} />아직 모름</label>
                  </div>
                  <p id={`owner-setting-status-${field.code}`} className={row.result === "error" ? "field-error" : "field-status"} aria-live="polite">
                    {row.result === "saved" ? "저장됨" : row.result === "error" ? "저장하지 못함" : row.mode === "unknown" ? "아직 모름" : row.value === "" ? "입력 필요" : "저장 전"}
                  </p>
                </div>
              );
            })}
          </div>
        </fieldset>
      ))}
      <div className="action-row sticky-actions"><button className="button-primary" type="button" disabled={!canMutate || busy || dirty.length === 0} onClick={() => void onSave(dirty)}>{busy ? "저장 중" : "초안 저장"}</button><p>초안을 저장해도 정책은 활성화되지 않습니다.</p></div>
    </section>
  );
}
