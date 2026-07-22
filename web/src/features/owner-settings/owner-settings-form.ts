import type { OwnerSettingInput, OwnerSettingsView } from "../../app/AppController";
import type { OwnerSettingField, OwnerSettingFieldCode } from "../../domain/owner-settings-wire";

export interface OwnerSettingEditorRow {
  readonly code: OwnerSettingFieldCode;
  readonly mode: "value" | "unknown";
  readonly value: string;
  readonly saved: OwnerSettingInput | null;
  readonly result: "idle" | "saved" | "error";
}

export type OwnerSettingsEditor = Record<OwnerSettingFieldCode, OwnerSettingEditorRow>;

function inputFromField(field: OwnerSettingField): OwnerSettingInput | null {
  if (field.state === "unanswered") return null;
  if (field.state === "unknown") return { field_code: field.code, state: "unknown", value: null };
  return { field_code: field.code, state: "value", value: field.value ?? "" };
}

function rowFromField(field: OwnerSettingField): OwnerSettingEditorRow {
  return { code: field.code, mode: field.state === "unknown" ? "unknown" : "value", value: field.value ?? "", saved: inputFromField(field), result: "idle" };
}

export function editorFromView(view: OwnerSettingsView): OwnerSettingsEditor {
  return Object.fromEntries(view.status.fields.map((statusField) => {
    const field = view.draft.fields.find((candidate) => candidate.code === statusField.code) ?? statusField;
    return [statusField.code, rowFromField(field)] as const;
  })) as OwnerSettingsEditor;
}

export function updateEditorField(editor: OwnerSettingsEditor, code: OwnerSettingFieldCode, update: { readonly mode?: "value" | "unknown"; readonly value?: string }): OwnerSettingsEditor {
  const current = editor[code];
  return { ...editor, [code]: { ...current, mode: update.mode ?? current.mode, value: update.value ?? current.value, result: "idle" } };
}

function currentInput(row: OwnerSettingEditorRow): OwnerSettingInput | null {
  if (row.mode === "unknown") return { field_code: row.code, state: "unknown", value: null };
  return row.value === "" ? null : { field_code: row.code, state: "value", value: row.value };
}

function sameInput(left: OwnerSettingInput | null, right: OwnerSettingInput | null): boolean {
  return left?.field_code === right?.field_code && left?.state === right?.state && left?.value === right?.value;
}

export function dirtyOwnerInputs(editor: OwnerSettingsEditor, orderedFields: readonly OwnerSettingField[]): OwnerSettingInput[] {
  return orderedFields.flatMap((field) => {
    const row = editor[field.code];
    const input = currentInput(row);
    return input === null || sameInput(input, row.saved) ? [] : [input];
  });
}

export function reconcileSavedField(editor: OwnerSettingsEditor, view: OwnerSettingsView, code: OwnerSettingFieldCode): OwnerSettingsEditor {
  const server = editorFromView(view)[code];
  return { ...editor, [code]: { ...server, result: "saved" } };
}

export function markOwnerSettingSaveError(editor: OwnerSettingsEditor, code: OwnerSettingFieldCode): OwnerSettingsEditor {
  return { ...editor, [code]: { ...editor[code], result: "error" } };
}
