# Proposed Usability Evaluation Plan — LabMotive

> **Execution Disclosure**: **`0` live human interviews conducted.** The 5 tasks below specify a pre-pilot moderated evaluation protocol.

## 5 Proposed Scripted Tasks (Unexecuted — 0 Interviews)
1. **Cross-Timezone Booking**: Switch timezone selector (`America/New_York` vs `UTC`), book a 1-hour slot on the `Optical Bench Interferometer`, and confirm stored canonical UTC slot renders accurately.
2. **Collision Rejection & Waitlist Fallback**: Attempt to book an overlapping time window on the same instrument, observe `409 Conflict`, and place the request onto the equipment waitlist.
3. **`UNKNOWN` Training Gate Verification**: Attempt to book `Cryo Vacuum Pump Bench` with `training_status=UNKNOWN` and confirm clear prerequisite explanation without silent failure.
4. **Cancellation & Waitlist Auto-Promotion**: Cancel the primary slot holder and verify the waitlisted request promotes cleanly to confirmed status.
5. **Technician Maintenance Hold & Issue Report**: Report a calibration drift issue, verify new bookings lock out (`maintenance_hold=1`), then clear the hold under `lab_tech` role (`403` blocked for `researcher`).
