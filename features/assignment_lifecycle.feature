Feature: Assignment lifecycle
  Normative behavior for the Assignment Service per openspec/specs/assignment-lifecycle.

  Scenario: Successful assignment transition
    Given an assignment in REQUESTED state
    When a valid TransitionAssignment command to ASSIGNED is accepted
    Then the assignment status becomes ASSIGNED
    And a StateTransitioned event for entity type Assignment is written in the same transaction