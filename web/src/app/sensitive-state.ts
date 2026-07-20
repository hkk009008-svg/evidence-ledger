export interface SensitiveStatePort {
  clearAll(): void;
}

export class SensitiveState implements SensitiveStatePort {
  business: unknown = null;
  ownerDraft: unknown = null;

  clearAll(): void {
    this.business = null;
    this.ownerDraft = null;
  }
}
