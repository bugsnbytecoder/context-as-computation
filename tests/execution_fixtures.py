"""In-memory historical execution payloads for tests. Not live authorization."""

from __future__ import annotations

from copy import deepcopy

STAGE_A_SYNTHETIC_EXECUTION = {
    "protocol_version": "1.1",
    "scientific_execution_authorized": False,
    "execute_inference": False,
    "execute_longhealth_inference": False,
    "stage_a_synthetic_authorized": True,
    "stage_a_status": "validated",
    "stage_b_longhealth_authorized": False,
    "authorized_by": "Nirman Khadka",
    "authorization_scope": "stage_a_synthetic_runner_validation_only",
    "open_longhealth": False,
    "open_task2": False,
    "open_task3": False,
    "construct_real_question_contexts": False,
    "groq_approved": False,
    "stage_c_authorized": False,
    "tasks_2_3_authorized": False,
}

STAGE_B_AUTHORIZED_EXECUTION = {
    "protocol_version": "1.1",
    "scientific_execution_authorized": True,
    "execute_inference": True,
    "execute_longhealth_inference": True,
    "stage_a_synthetic_authorized": True,
    "stage_a_status": "validated",
    "stage_b_longhealth_authorized": True,
    "stage_b_scope": "task1_development_40_only",
    "authorized_by": "Nirman Khadka",
    "authorization_scope": "stage_b_task1_development_40_only",
    "open_longhealth": True,
    "open_task2": False,
    "open_task3": False,
    "construct_real_question_contexts": True,
    "groq_approved": False,
    "stage_c_authorized": False,
    "tasks_2_3_authorized": False,
}


def stage_a_execution() -> dict:
    return deepcopy(STAGE_A_SYNTHETIC_EXECUTION)


def stage_b_authorized_execution() -> dict:
    return deepcopy(STAGE_B_AUTHORIZED_EXECUTION)


STAGE_B_HISTORY = {
    "authorized_by": "Nirman Khadka",
    "authorization_scope": "stage_b_task1_development_40_only",
    "authorization_date": "2026-09-14T17:16:00-05:00",
    "starting_commit": "4618150f3d25c9c0703533158d5f289ee2300e6d",
    "execution_commit": "9d3ba8e39d194c39155de855160f4469153dafa8",
    "completed_run_identity": "context_budget_sweep_stage_b_task1_dev40_v1_1",
    "execution_started_at": "2026-09-14T17:16:00-05:00",
    "execution_completed_at": "2026-09-14T21:00:00-05:00",
    "n_items": 40,
    "n_patients": 4,
}

STAGE_C_AUTHORIZED_EXECUTION = {
    "protocol_version": "1.1",
    "scientific_execution_authorized": True,
    "execute_inference": True,
    "execute_longhealth_inference": True,
    "stage_a_synthetic_authorized": False,
    "stage_a_status": "validated",
    "stage_b_longhealth_authorized": False,
    "stage_b_authorization_status": "consumed_and_closed",
    "stage_b_scope": "task1_development_40_only",
    "stage_b_status": "completed_pending_human_interpretation",
    "stage_c_authorized": True,
    "stage_c_scope": "task1_remaining_160_only",
    "stage_c_status": "authorized_executing",
    "status": "stage_c_task1_remaining_160_authorized",
    "authorization_scope": "stage_c_task1_remaining_160_only",
    "authorization_basis": "professor_requested_more_patients",
    "authorized_by": "Nirman Khadka",
    "open_longhealth": True,
    "open_task2": False,
    "open_task3": False,
    "construct_real_question_contexts": True,
    "groq_approved": False,
    "tasks_2_3_authorized": False,
    "stage_b_authorization_history": STAGE_B_HISTORY,
}


def stage_c_authorized_execution() -> dict:
    return deepcopy(STAGE_C_AUTHORIZED_EXECUTION)
