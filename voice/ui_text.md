# Words on the director's desk

For the dashboard builder and the Rules person. Use these exactly, so the whole prototype sounds like one voice.

## Page

- Page title: **Today's follow-ups**
- Under the title: `Who should hear from QWELL next, and what needs you.`

## Columns

| Column key | Heading | Line under the heading |
|---|---|---|
| `ready` | **Ready to send** | Drafts waiting for your OK. |
| `needs_you` | **Needs you** | A decision only you can make. |
| `do_not_contact` | **Do not contact** | They asked us to stop. We won't write. |

Empty column: `Nothing here right now.`

## On each card

- Quote label: **In their words**
- Reason label: **Why it's here**
- Draft label: **Draft reply**
- Labels: **Next step** · **Owner** · **Follow up by**
- On Needs you cards for businesses: **Talking points for your call** (shown only to the director, never sent)

## Buttons

- On a draft: **Approve** · **Edit** · **I'll handle this**
- After Approve: `Approved. Saved to the outbox. Nothing is sent from this demo.`
- After I'll handle this: `Moved to you. The agent won't write to them.`

## Top bar

- Clock: `Today in the demo: {date}`
- Clock button: **Move ahead a week**
- Pause switch, on: **Agent running**
- Pause switch, off: **Agent paused**. Under it: `Nothing goes out while paused. Drafts wait here.`
- Export button: **Download CSV**

## Director's update (3 lines, top of the page)

Template:

```
{n} ready for your OK{ (name, due day)}.
{n} need you{ (name: what they asked)}.
{n} asked us to stop{ (name)}.
```

Example, December 14:

```
1 ready for your OK (Juniper Co-op, due Fri Dec 18).
1 needs you (Blue Lantern: $500 for naming rights).
1 asked us to stop (Cedar Studio).
```

## Blocked reasons (for the log and the Do not contact column)

Plain, one line, with the date and the note ID. The person and their request come first.

| Why it was blocked | Line |
|---|---|
| They asked to stop in a reply | `{name} asked us to stop on {date} ({note_id}).` |
| On the do-not-contact list | `{name} is on QWELL's do-not-contact list.` |
| Paused fundraising appeals | `{name} paused fundraising emails on {date}. Program updates still go.` |
| Unsubscribed from everything | `{name} unsubscribed on {date}. No emails of any kind.` |
| Paused a monthly gift | `{name} paused their monthly gift on {date}. That's a giving change, not an email opt-out.` |
| Duplicate gift | `Same gift listed twice ({platform}, {date}). Counted once.` |
| Needs a person | `{name} asked about {topic}. That's your call.` |
| Asked us to check back later | `{name} asked us to check back in {month}. Follow-up set for {date}.` |

Example for the demo:

```
Year-end appeal to Alex: blocked. Alex paused fundraising emails on Dec 8. Program updates still go.
```
