import { describe, expect, it } from "vitest";

import { decodeOwnerSettingsReadResponse } from "../../api/owner-settings-decoders";
import type { OwnerSettingsView } from "../../app/AppController";
import type { OwnerPolicyVersionsPage, OwnerSettingsDraft, OwnerSettingsReadEnvelope, OwnerSettingsStatus } from "../../domain/owner-settings-wire";
import { ownerPolicyVersions, ownerSettingsDraft, ownerSettingsStatus } from "../../test/synthetic-wire";
import { dirtyOwnerInputs, editorFromView, reconcileSavedField, updateEditorField } from "./owner-settings-form";

function decodedView(): OwnerSettingsView {
  const status = decodeOwnerSettingsReadResponse("get_owner_settings_status", ownerSettingsStatus) as OwnerSettingsReadEnvelope<OwnerSettingsStatus>;
  const draft = decodeOwnerSettingsReadResponse("get_owner_settings_draft", ownerSettingsDraft, { draft_revision_id: 7 }) as OwnerSettingsReadEnvelope<OwnerSettingsDraft>;
  const history = decodeOwnerSettingsReadResponse("list_owner_policy_versions", ownerPolicyVersions, { limit: 20 }) as OwnerSettingsReadEnvelope<OwnerPolicyVersionsPage>;
  return { status: status.data, draft: draft.data, history: history.data };
}

describe("owner settings memory editor", () => {
  it("keeps ten rows and returns only dirty payloads in server order", () => {
    const view = decodedView();
    let editor = editorFromView(view);
    editor = updateEditorField(editor, "linear_rate_regular", { mode: "value", value: "0.25" });
    editor = updateEditorField(editor, "linear_rate_half_special", { mode: "unknown" });

    expect(Object.keys(editor)).toHaveLength(10);
    expect(dirtyOwnerInputs(editor, view.status.fields)).toEqual([
      { field_code: "linear_rate_regular", state: "value", value: "0.25" },
      { field_code: "linear_rate_half_special", state: "unknown", value: null },
    ]);
  });

  it("reconciles only the successful row and preserves another unsaved local value", () => {
    const before = decodedView();
    let editor = editorFromView(before);
    editor = updateEditorField(editor, "linear_rate_regular", { mode: "value", value: "0.25" });
    editor = updateEditorField(editor, "linear_rate_half_special", { mode: "value", value: "unsaved-local-value" });
    const returned = decodedView();
    returned.status.fields = returned.status.fields.map((field) => field.code === "linear_rate_regular"
      ? { ...field, state: "value", value: "0.25" }
      : field) as typeof returned.status.fields;
    returned.draft.fields = returned.status.fields;

    const reconciled = reconcileSavedField(editor, returned, "linear_rate_regular");
    expect(reconciled.linear_rate_regular.saved).toEqual({ field_code: "linear_rate_regular", state: "value", value: "0.25" });
    expect(reconciled.linear_rate_half_special.value).toBe("unsaved-local-value");
  });
});
