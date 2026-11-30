---
title: "Inverse kinematics on the Jacobian"
summary: "Jacobian, single-step and full-solve IK services for any URDF robot, built on my Project 3 runtime. Each solve returns the best configuration it reached, within joint limits, and every expected value in the tests comes from an independent forward-kinematics reference. As an extension, a runtime built on this code drives a real Trossen RX200 arm."
status: published
preview: "previews/p4-ik.mp4"
order: 40
course: "ROB 380 · Project 4"
courseProject: 4
tags: ["inverse kinematics", "Jacobian", "pseudoinverse", "URDF", "rosbridge", "Python"]
date: "2026-11"
video: "videos/rx200-arm.mp4"
videoCaption: "An extension beyond the assignment: a real Trossen RX200 arm, run by a runtime built on my Project 4 kinematics code. In my web panel I drag the joint sliders to preview a pose, then press Move joints and the arm goes there. These are joint-space moves; the side and top views in the corner are the panel's own drawing. No IK move is shown."
highlights:
  - "Jacobians agree with central differences to about 1e-10"
  - "54 random solves checked against a naive reference iteration"
  - "2000 full-pose iterations on real robot models in about 0.1 s"
  - "19 tests, every expected value from an independent 4×4-matrix FK"
---

## The problem

[Project 3](../p3-forward-kinematics/) answers "where is every link, given the joint angles?" Inverse kinematics asks the reverse: which joint angles put the end effector at a target? This project adds three services to the same runtime, for whatever robot is loaded as `robot_description`:

- `/ik/robot_jacobian`, the checkpoint: the manipulator Jacobian for the chain from the root to an end-effector link;
- `/ik/solve_robot_step`: one IK step toward a target;
- `/ik/solve_robot`: the full iteration, until the error is within tolerance or the iterations run out.

Targets can be a position only or a full pose. Steps can use the Jacobian transpose or the damped pseudoinverse. As in Projects 1–3, there are no kinematics, transform or linear-algebra libraries.

## Design

- **Built on Project 3.** The gateway, parameter server, URDF parser and transforms are Project 3's, unchanged. The new parts are the chain kinematics, the Jacobian, the step and the solve loop (all pure functions), my own linear algebra, and the service node.
- **Always the current robot.** Every request reads `robot_description` fresh and re-parses only when its version changes. Every reply carries the version it was computed for, errors included. While the newest description is invalid, requests are rejected.
- **Jacobian rows.** A revolute joint contributes `[ẑ × (p_e − p_i); ẑ]` and a prismatic joint `[R_i·a; 0]`, with each joint's frame taken after its `<origin>` and before its motion.
- **One step.** The error is the position difference, plus the rotation vector between the target and current orientations for a full pose. The transpose method steps `Δq = α·Jᵀe`. The pseudoinverse method steps `Δq = α·Jᵀ(JJᵀ + λ²I)⁻¹e`, solved as a 3×3 or 6×6 system by Gaussian elimination with partial pivoting. If that system is singular, for example with no damping on a planar arm, it falls back to the minimum-norm pseudoinverse from a Jacobi eigen-decomposition instead of failing.
- **The solve.** The loop follows the course's iteration: check the error, stop if it is within tolerance or out of iterations, step, then clamp revolute and prismatic joints to their limits. On an unreachable target, damped steps near the stretched-out singularity can oscillate, so if the solve never converges it returns the best configuration it visited, not the last one. Its reported error and convergence are always computed from the configuration it returns. A non-finite step stops the loop, so no `NaN` reaches the wire.

## How I checked it

The tests take every expected value from a separate forward kinematics written with plain 4×4 matrices, not from my solver:
- Jacobians against central differences, agreeing to about 1e-10;
- single steps against a finite-difference Jacobian and the test's own linear solve;
- the true error of every configuration a solve returns.

There are 19 tests: 9 for the checkpoint, 9 for the final, and the kit's example. Beyond the suite, I checked:
- every link of real robot descriptions, including the RPO humanoid and the ROB 380 arm, against finite differences;
- 54 random solves against a naive reference iteration. All stayed within limits, and every one the specification says must converge did;
- 2000 full-pose iterations on those robots: about 0.1 s, and about 0.4 s with four clients at once.

## Extension: a real RX200 arm

To run a physical arm, I extended the runtime into a client for a Trossen (Interbotix) RX200. It talks over a websocket to the `rosbridge_server` on the robot's computer, which runs the ROS 2 driver. The Project 4 bus, parameter server, URDF parser, kinematics and IK services come along unchanged, with the RX200's description preloaded, and the client itself uses only the Python standard library.

A web panel drives it. Moving a joint slider only draws a dashed preview, from forward kinematics on the arm's URDF. Nothing moves until you press **Move joints**. The runtime refuses any goal outside the joint limits, every move takes at least a second, and the arm won't move without a recent joint state or while its torque is off. On the real arm I have run joint moves, the gripper, and the Home and Sleep poses.

The panel also has a closed-form IK for a gripper target: the waist angle from `atan2(y, x)`, then the law of cosines in the arm's vertical plane. On 300 random poses its result matches the URDF's forward kinematics to 1e-9 m. That part is tested in software only; IK moves haven't run on the real arm yet.

## Credits and AI use

- RX200 robot description: Interbotix (Trossen Robotics), via the course's [RX200 tutorial](https://github.com/tianyiy-tim/rx200-rob380).
- Specification, starter kit and autograder: AutoRob (ROB 380), University of Michigan.

<p class="todo">TODO before publishing: state in your own words how you used AI tools on this project. Course policy requires the disclosure, and the course permits the use itself.</p>
