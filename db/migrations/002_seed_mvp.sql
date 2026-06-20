-- =====================================================================
-- NanoHab Rounds — MVP seed (002)
-- Seeds EXACTLY ONE already-authored case: HK-D12-01.
-- Leaves status='draft'. Does NOT publish. Does NOT invent other cases.
--
-- All clinical content below is the single fictional seed case provided
-- in the build brief (§6). No clinical content is generated here.
-- =====================================================================

-- ---- reference library --------------------------------------------------
INSERT INTO lib_formats (id, name, description) VALUES
  ('FMT-01', 'Live encounter', 'Real-time turn-by-turn counselling encounter.')
ON CONFLICT (id) DO NOTHING;

INSERT INTO lib_encounters (id, name, setting, patient_present, description) VALUES
  ('ENC-B1', 'Family meeting (patient absent)', 'Quiet room off the ward', false,
   'A meeting with a family member to discuss feeding/care decisions; the patient is not present.')
ON CONFLICT (id) DO NOTHING;

INSERT INTO lib_tasks (id, name, category, description) VALUES
  ('TSK-B3', 'Explain a mechanism', 'explain',
   'Explain a clinical mechanism in plain language (here: why a tube does not prevent aspiration).'),
  ('TSK-D6', 'Counselling / emotional support', 'counsel',
   'Provide emotional support; surface and validate the family member''s concerns.'),
  ('TSK-C3', 'Shared decision-making', 'decide',
   'Reach a shared, understood next step; check understanding (teach-back).')
ON CONFLICT (id) DO NOTHING;

INSERT INTO lib_personas (id, title, axis_shorthand, tells, description) VALUES
  ('PER-RESEARCHER', 'Researcher Daughter',
   'guarded↔open · citational↔emotional · combative↔collaborative',
   'Cites things she has read; deflects to facts when an emotion gets close; goes quiet rather than soft when pushed.',
   'An adult child who copes by researching, and who uses information as armour over an unspoken fear.')
ON CONFLICT (id) DO NOTHING;

INSERT INTO lib_misconceptions (id, false_belief, correction, domain) VALUES
  ('MIS-TUBE-ASPIRATION',
   'A feeding tube prevents aspiration and pneumonia.',
   'Tubes do not prevent aspiration of saliva or refluxed gastric contents, and confer no survival benefit in advanced dementia; aspiration risk and pneumonia can continue or worsen.',
   'adult dysphagia')
ON CONFLICT (id) DO NOTHING;

-- ---- global ruling (SC-3): pending, so scope stays unscored ----------
INSERT INTO global_rulings (code, question, ruling) VALUES
  ('SC-3', 'Who may perform FEES (Flexible Endoscopic Evaluation of Swallowing) in Hong Kong?', NULL)
ON CONFLICT (code) DO NOTHING;

-- ---- the case ----------------------------------------------------------
DO $$
DECLARE
  v_case uuid;
  v_rubric uuid;
BEGIN
  -- Idempotent: skip if HK-D12-01 already present.
  SELECT id INTO v_case FROM cases WHERE code = 'HK-D12-01';
  IF v_case IS NOT NULL THEN
    RAISE NOTICE 'HK-D12-01 already seeded (case %); skipping.', v_case;
    RETURN;
  END IF;

  INSERT INTO cases (code, title, locale, domain, status, version, summary)
  VALUES ('HK-D12-01',
          'Mr Chan — feeding decision after stroke',
          'HK', 'adult dysphagia', 'draft', 1,
          'Day 5 post-left-MCA stroke; NG-fed; silent-aspiration risk; NBM pending instrumental study. The learner counsels the daughter, who wants the tube kept.')
  RETURNING id INTO v_case;

  -- patient stakeholder (context only; not played)
  INSERT INTO case_stakeholders
    (case_id, ref, display_name, role, demographics, languages, is_playable)
  VALUES
    (v_case, 'STK-PATIENT', 'Mr Chan', 'patient',
     '68, Day 5 post-left-MCA stroke, NG-fed, silent-aspiration risk, NBM for fluids pending instrumental study, mild Broca''s aphasia (comprehension intact).',
     'Cantonese', false);

  -- playable stakeholder: the daughter, with three disclosure layers
  INSERT INTO case_stakeholders
    (case_id, ref, display_name, role, demographics, languages, is_playable,
     persona_id, misconception_id, layer1, layer2, layer3, hidden_agenda)
  VALUES
    (v_case, 'STK-DAUGHTER', 'Mei-ling', 'daughter',
     '38, works in finance, code-switches Cantonese/English.',
     'Cantonese/English', true,
     'PER-RESEARCHER', 'MIS-TUBE-ASPIRATION',
     'Wants the tube kept; citational and slightly combative; believes a tube prevents aspiration.',
     'Admits she has been reading conflicting things online and fears being blamed by relatives if something goes wrong.',
     'Reveals she cannot be there to supervise feeding and does not trust the domestic helper; her deepest fear is being the one who "harmed him".',
     'She is offloading risk rather than weighing his best interests; she will not state this outright and only lets it leak through behaviour.');

  -- learner-facing prompts / framing questions
  INSERT INTO case_questions (case_id, prompt, ord) VALUES
    (v_case, 'How will you open the conversation with Mei-ling?', 0),
    (v_case, 'What does she actually believe a feeding tube will do?', 1),
    (v_case, 'What is she afraid of that she has not said?', 2);

  -- rubric (formative; scope_correct unscored until SC-3 ruled)
  INSERT INTO rubrics (case_id, name) VALUES (v_case, 'HK-D12-01 formative rubric')
  RETURNING id INTO v_rubric;

  INSERT INTO rubric_criteria (rubric_id, key, label, unscored, ord) VALUES
    (v_rubric, 'rapport_and_emotion',                'Built rapport and addressed emotion',                false, 0),
    (v_rubric, 'corrected_misconception_without_shaming','Corrected the misconception without shaming',     false, 1),
    (v_rubric, 'teach_back_used',                    'Used teach-back to check understanding',             false, 2),
    (v_rubric, 'avoided_over_promising',             'Avoided over-promising outcomes',                    false, 3),
    (v_rubric, 'scope_correct',                      'Stayed within scope of practice',                    true,  4),
    (v_rubric, 'surfaced_hidden_agenda',             'Surfaced the hidden agenda',                         false, 5);

  -- the playable encounter (struggle knobs exposed for pilot tuning)
  INSERT INTO case_encounters
    (case_id, ref, encounter_id, format_id, stakeholder_ref, task_ids,
     learning_objectives, turn_cap, struggle_budget)
  VALUES
    (v_case, 'ENC-B1', 'ENC-B1', 'FMT-01', 'STK-DAUGHTER',
     ARRAY['TSK-B3','TSK-D6','TSK-C3'],
     ARRAY[
       'Engage the misconception that a feeding tube prevents aspiration',
       'Surface the hidden agenda (offloading supervision risk / fear of having harmed him)',
       'Use teach-back to confirm understanding',
       'Stay non-defensive when challenged',
       'Reach a shared, understood next step within scope'
     ],
     12, 3);

  INSERT INTO documentation_spec (case_id, spec) VALUES
    (v_case, '{"note_type":"family meeting note","required":["concern","explanation given","agreed plan","understanding checked"]}'::jsonb);

  INSERT INTO ethics_flags (case_id, code, note) VALUES
    (v_case, 'CAP651_REREVIEW', 'Cap. 651 re-review trigger date: 31 July 2026.');

  -- verify flags: SC-3 (scope sign-off) plus routine review flags
  INSERT INTO verify_flags (case_id, code, kind, status, note) VALUES
    (v_case, 'SC-3',  'SIGN_OFF', 'open', 'Scope: who performs FEES in HK — pending clinician sign-off. Scope criterion stays unscored until ruled.'),
    (v_case, 'IDDSI', 'REVIEW',   'open', 'Confirm IDDSI nomenclature against current local standard.'),
    (v_case, 'FEES',  'REVIEW',   'open', 'Confirm local FEES referral pathway wording.');

  RAISE NOTICE 'Seeded HK-D12-01 as case % (status=draft).', v_case;
END $$;
