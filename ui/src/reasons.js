export const zeroDayReasons = [
  { label: 'Choose a reason', value: '' },
  { label: 'On leave', value: '1' },
  { label: 'Suspension of work', value: '8' },
  { label: 'Strike or lockout', value: '9' },
  { label: 'No work', value: '11' },
]
export const settlementReasons = [
  { label: 'Choose a reason', value: '' },
  ...['Resigned', 'Retired', 'Dismissed', 'Retrenched', 'Left a fixed-term contract', 'Disabled', 'Died'].map((value) => ({
    label: value,
    value,
  })),
]
export const leavingReasons = [
  { label: 'Choose a reason', value: '' },
  { label: 'Left service', value: 'Left service' },
  { label: 'Retired', value: 'Retired' },
  { label: 'Retrenchment', value: 'Retrenchment' },
  { label: 'Died', value: 'Expired' },
]
