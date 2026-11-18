begin;

-- Deterministic, synthetic portfolio data. It does not describe real contracts or allegations.
insert into groundtruth.data_sources (
    id, provider_key, display_name, source_url, country_code, source_type,
    license_name, is_public, provenance
) values (
    '00000000-0000-4000-8000-000000000001',
    'demo-py',
    'GROUNDTRUTH Punjab synthetic fixture',
    'fixture://fixtures/demo/projects.json',
    'IN',
    'demo',
    'Synthetic fixture — not for factual use',
    true,
    '{"synthetic":true,"schemaVersion":"1.0.0"}'::jsonb
)
on conflict (provider_key) do update set
    display_name = excluded.display_name,
    source_url = excluded.source_url,
    country_code = excluded.country_code,
    source_type = excluded.source_type,
    license_name = excluded.license_name,
    is_public = excluded.is_public,
    provenance = excluded.provenance;

insert into groundtruth.pipeline_runs (
    id, data_source_id, pipeline_name, pipeline_version, status,
    started_at, finished_at, success_count, metadata
) values (
    '00000000-0000-4000-8000-000000000002',
    '00000000-0000-4000-8000-000000000001',
    'demo-seed',
    '1.0.0',
    'succeeded',
    '2026-01-15T00:00:00Z',
    '2026-01-15T00:00:01Z',
    7,
    '{"synthetic":true,"deterministic":true}'::jsonb
)
on conflict (id) do update set
    status = excluded.status,
    finished_at = excluded.finished_at,
    success_count = excluded.success_count,
    metadata = excluded.metadata;

insert into raw.source_records (
    id, data_source_id, pipeline_run_id, external_source_id, record_type,
    source_url, retrieved_at, payload, payload_hash, provenance
) values (
    '00000000-0000-4000-8000-000000000003',
    '00000000-0000-4000-8000-000000000001',
    '00000000-0000-4000-8000-000000000002',
    'projects-v1',
    'fixture_manifest',
    'fixture://fixtures/demo/projects.json',
    '2026-01-15T00:00:00Z',
    '{"fixture":"projects.json","schemaVersion":"1.0.0"}'::jsonb,
    encode(digest('{"fixture":"projects.json","schemaVersion":"1.0.0"}', 'sha256'), 'hex'),
    '{"synthetic":true}'::jsonb
)
on conflict (id) do nothing;

insert into groundtruth.organizations (
    id, data_source_id, pipeline_run_id, source_record_id, external_source_id,
    canonical_name, normalized_name, organization_type, country_code, provenance
) values
    (
        '10000000-0000-4000-8000-000000000001',
        '00000000-0000-4000-8000-000000000001',
        '00000000-0000-4000-8000-000000000002',
        '00000000-0000-4000-8000-000000000003',
        'demo-agency-mopc',
        'Ministerio de Obras Públicas y Comunicaciones — Synthetic',
        'ministerio de obras publicas y comunicaciones synthetic',
        'government', 'PY', '{"synthetic":true}'::jsonb
    ),
    ('11000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', 'demo-org-001', 'Consorcio Camino Claro', 'consorcio camino claro', 'consortium', 'PY', '{"synthetic":true}'::jsonb),
    ('11000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', 'demo-org-002', 'Vías del Este S.A.', 'vias del este', 'company', 'PY', '{"synthetic":true}'::jsonb),
    ('11000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', 'demo-org-003', 'Infraestructura Guaraní S.A.', 'infraestructura guarani', 'company', 'PY', '{"synthetic":true}'::jsonb),
    ('11000000-0000-4000-8000-000000000004', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', 'demo-org-004', 'Obras del Paraná S.A.', 'obras del parana', 'company', 'PY', '{"synthetic":true}'::jsonb),
    ('11000000-0000-4000-8000-000000000005', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', 'demo-org-005', 'Chaco Ingeniería S.A.', 'chaco ingenieria', 'company', 'PY', '{"synthetic":true}'::jsonb),
    ('11000000-0000-4000-8000-000000000006', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', 'demo-org-006', 'Red Vial Metropolitana', 'red vial metropolitana', 'company', 'PY', '{"synthetic":true}'::jsonb),
    ('11000000-0000-4000-8000-000000000007', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', 'demo-org-007', 'Consorcio Horizonte Vial', 'consorcio horizonte vial', 'consortium', 'PY', '{"synthetic":true}'::jsonb)
on conflict (data_source_id, external_source_id) do update set
    canonical_name = excluded.canonical_name,
    normalized_name = excluded.normalized_name,
    organization_type = excluded.organization_type,
    country_code = excluded.country_code,
    provenance = excluded.provenance;

insert into groundtruth.organization_aliases (
    id, organization_id, pipeline_run_id, alias, normalized_alias,
    confidence, resolution_method, evidence
) values
    ('12000000-0000-4000-8000-000000000001', '11000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000002', 'VIAS DEL ESTE SA', 'vias del este', 0.9900, 'demo_exact_normalized', '{"synthetic":true,"legalSuffixRemoved":true}'::jsonb),
    ('12000000-0000-4000-8000-000000000002', '11000000-0000-4000-8000-000000000007', '00000000-0000-4000-8000-000000000002', 'CONS. HORIZONTE VIAL', 'cons horizonte vial', 0.9100, 'demo_fuzzy', '{"synthetic":true,"tokenSimilarity":0.94}'::jsonb)
on conflict (organization_id, normalized_alias) do update set
    alias = excluded.alias,
    confidence = excluded.confidence,
    resolution_method = excluded.resolution_method,
    evidence = excluded.evidence;

insert into groundtruth.projects (
    id, data_source_id, pipeline_run_id, source_record_id, external_source_id,
    name, description, country_code, administrative_area, sector, project_status,
    is_synthetic, is_public, published_at, provenance
) values
    ('20000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', 'demo-py-001', 'Ludhiana Municipal Corporation — Southern Ring Road Package 1', 'Synthetic low-review-priority road project.', 'IN', 'Ludhiana', 'roads', 'completed', true, true, '2026-01-15T00:00:00Z', '{"synthetic":true,"fixturePattern":"low-risk"}'::jsonb),
    ('20000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', 'demo-py-002', 'Amritsar Urban Stormwater Drainage & Road Improvement', 'Synthetic procurement anomaly example.', 'IN', 'Amritsar', 'roads', 'completed', true, true, '2026-01-15T00:00:00Z', '{"synthetic":true,"fixturePattern":"procurement-anomaly"}'::jsonb),
    ('20000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', 'demo-py-003', 'Jalandhar Bypass Widening & Strengthening — NH-44 Link', 'Synthetic network anomaly example.', 'IN', 'Jalandhar', 'roads', 'active', true, true, '2026-01-15T00:00:00Z', '{"synthetic":true,"fixturePattern":"network-anomaly"}'::jsonb),
    ('20000000-0000-4000-8000-000000000004', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', 'demo-py-004', 'Bathinda Canal Distributary Lining & Feeder Corridor', 'Synthetic temporal anomaly example.', 'IN', 'Bathinda', 'roads', 'completed', true, true, '2026-01-15T00:00:00Z', '{"synthetic":true,"fixturePattern":"temporal-anomaly"}'::jsonb),
    ('20000000-0000-4000-8000-000000000005', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', 'demo-py-005', 'Patiala Heritage Precinct Road Rehabilitation & Drainage', 'Synthetic physical evidence mismatch example.', 'IN', 'Patiala', 'roads', 'active', true, true, '2026-01-15T00:00:00Z', '{"synthetic":true,"fixturePattern":"satellite-mismatch"}'::jsonb),
    ('20000000-0000-4000-8000-000000000006', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', 'demo-py-006', 'Jalandhar West Urban Bypass — Sector 4 Connector', 'Synthetic geographic overlap example.', 'IN', 'Jalandhar', 'roads', 'active', true, true, '2026-01-15T00:00:00Z', '{"synthetic":true,"fixturePattern":"geographic-overlap"}'::jsonb),
    ('20000000-0000-4000-8000-000000000007', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', 'demo-py-007', 'SAS Nagar (Mohali) Industrial Corridor — Arterial Road 9', 'Synthetic multi-view high-RGS example.', 'IN', 'SAS Nagar', 'roads', 'active', true, true, '2026-01-15T00:00:00Z', '{"synthetic":true,"fixturePattern":"multi-view-high-rgs"}'::jsonb)
on conflict (data_source_id, external_source_id) do update set
    name = excluded.name,
    description = excluded.description,
    administrative_area = excluded.administrative_area,
    project_status = excluded.project_status,
    is_synthetic = excluded.is_synthetic,
    is_public = excluded.is_public,
    published_at = excluded.published_at,
    provenance = excluded.provenance;

insert into groundtruth.contracts (
    id, project_id, data_source_id, pipeline_run_id, source_record_id,
    issuing_organization_id, external_source_id, title, procurement_method,
    contract_status, value_amount, currency, tender_start_at, tender_end_at,
    award_at, execution_start_at, planned_completion_at, provenance
) values
    ('30000000-0000-4000-8000-000000000001', '20000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', '10000000-0000-4000-8000-000000000001', 'demo-contract-001', 'Ludhiana Municipal Corporation — Southern Ring Road Package 1', 'open', 'complete', 1840000, 'USD', '2024-01-05', '2024-02-20', '2024-03-01', '2024-03-20', '2024-11-30', '{"synthetic":true}'::jsonb),
    ('30000000-0000-4000-8000-000000000002', '20000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', '10000000-0000-4000-8000-000000000001', 'demo-contract-002', 'Amritsar Urban Stormwater Drainage & Road Improvement', 'open', 'complete', 3260000, 'USD', '2024-02-01', '2024-02-08', '2024-02-10', '2024-03-01', '2024-12-15', '{"synthetic":true}'::jsonb),
    ('30000000-0000-4000-8000-000000000003', '20000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', '10000000-0000-4000-8000-000000000001', 'demo-contract-003', 'Jalandhar Bypass Widening & Strengthening — NH-44 Link', 'open', 'active', 2910000, 'USD', '2024-03-01', '2024-04-10', '2024-04-20', '2024-05-01', '2025-02-28', '{"synthetic":true}'::jsonb),
    ('30000000-0000-4000-8000-000000000004', '20000000-0000-4000-8000-000000000004', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', '10000000-0000-4000-8000-000000000001', 'demo-contract-004', 'Bathinda Canal Distributary Lining & Feeder Corridor', 'open', 'complete', 4720000, 'USD', '2024-01-15', '2024-03-01', '2024-03-15', '2024-04-01', '2025-01-31', '{"synthetic":true}'::jsonb),
    ('30000000-0000-4000-8000-000000000005', '20000000-0000-4000-8000-000000000005', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', '10000000-0000-4000-8000-000000000001', 'demo-contract-005', 'Patiala Heritage Precinct Road Rehabilitation & Drainage', 'open', 'active', 6980000, 'USD', '2024-04-01', '2024-05-20', '2024-06-01', '2024-06-20', '2025-08-31', '{"synthetic":true}'::jsonb),
    ('30000000-0000-4000-8000-000000000006', '20000000-0000-4000-8000-000000000006', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', '10000000-0000-4000-8000-000000000001', 'demo-contract-006', 'Jalandhar West Urban Bypass — Sector 4 Connector', 'open', 'active', 8150000, 'USD', '2024-02-01', '2024-03-25', '2024-04-05', '2024-05-01', '2025-10-31', '{"synthetic":true}'::jsonb),
    ('30000000-0000-4000-8000-000000000007', '20000000-0000-4000-8000-000000000007', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003', '10000000-0000-4000-8000-000000000001', 'demo-contract-007', 'SAS Nagar (Mohali) Industrial Corridor — Arterial Road 9', 'open', 'active', 9420000, 'USD', '2024-03-10', '2024-04-20', '2024-05-01', '2024-05-15', '2025-12-15', '{"synthetic":true}'::jsonb)
on conflict (data_source_id, external_source_id) do update set
    title = excluded.title,
    contract_status = excluded.contract_status,
    value_amount = excluded.value_amount,
    currency = excluded.currency,
    provenance = excluded.provenance;

insert into groundtruth.bids (
    id, contract_id, bidder_organization_id, data_source_id, pipeline_run_id,
    external_source_id, bid_status, amount, currency, submitted_at, provenance
) values
    ('31000000-0000-4000-8000-000000000001', '30000000-0000-4000-8000-000000000001', '11000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'demo-bid-001-a', 'valid', 1840000, 'USD', '2024-02-18', '{"synthetic":true}'::jsonb),
    ('31000000-0000-4000-8000-000000000002', '30000000-0000-4000-8000-000000000001', '11000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'demo-bid-001-b', 'valid', 1915000, 'USD', '2024-02-18', '{"synthetic":true}'::jsonb),
    ('31000000-0000-4000-8000-000000000003', '30000000-0000-4000-8000-000000000002', '11000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'demo-bid-002-a', 'valid', 3260000, 'USD', '2024-02-07', '{"synthetic":true}'::jsonb)
on conflict (data_source_id, external_source_id) do update set
    bid_status = excluded.bid_status,
    amount = excluded.amount,
    provenance = excluded.provenance;

insert into groundtruth.awards (
    id, contract_id, supplier_organization_id, data_source_id, pipeline_run_id,
    external_source_id, award_status, amount, currency, awarded_at, provenance
) values
    ('40000000-0000-4000-8000-000000000001', '30000000-0000-4000-8000-000000000001', '11000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'demo-award-001', 'active', 1840000, 'USD', '2024-03-01', '{"synthetic":true}'::jsonb),
    ('40000000-0000-4000-8000-000000000002', '30000000-0000-4000-8000-000000000002', '11000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'demo-award-002', 'active', 3260000, 'USD', '2024-02-10', '{"synthetic":true}'::jsonb),
    ('40000000-0000-4000-8000-000000000003', '30000000-0000-4000-8000-000000000003', '11000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'demo-award-003', 'active', 2910000, 'USD', '2024-04-20', '{"synthetic":true}'::jsonb),
    ('40000000-0000-4000-8000-000000000004', '30000000-0000-4000-8000-000000000004', '11000000-0000-4000-8000-000000000004', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'demo-award-004', 'active', 4720000, 'USD', '2024-03-15', '{"synthetic":true}'::jsonb),
    ('40000000-0000-4000-8000-000000000005', '30000000-0000-4000-8000-000000000005', '11000000-0000-4000-8000-000000000005', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'demo-award-005', 'active', 6980000, 'USD', '2024-06-01', '{"synthetic":true}'::jsonb),
    ('40000000-0000-4000-8000-000000000006', '30000000-0000-4000-8000-000000000006', '11000000-0000-4000-8000-000000000006', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'demo-award-006', 'active', 8150000, 'USD', '2024-04-05', '{"synthetic":true}'::jsonb),
    ('40000000-0000-4000-8000-000000000007', '30000000-0000-4000-8000-000000000007', '11000000-0000-4000-8000-000000000007', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'demo-award-007', 'active', 9420000, 'USD', '2024-05-01', '{"synthetic":true}'::jsonb)
on conflict (data_source_id, external_source_id) do update set
    award_status = excluded.award_status,
    amount = excluded.amount,
    currency = excluded.currency,
    awarded_at = excluded.awarded_at,
    provenance = excluded.provenance;

insert into groundtruth.project_locations (
    id, project_id, data_source_id, pipeline_run_id, external_source_id, location,
    textual_location, administrative_area, location_method, confidence,
    validation_status, is_primary, provenance
) values
    ('50000000-0000-4000-8000-000000000001', '20000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'demo-location-001', st_setsrid(st_makepoint(75.85, 30.88), 4326)::geography, 'Ludhiana', 'Ludhiana', 'fixture_coordinate', 'HIGH', 'validated', true, '{"synthetic":true}'::jsonb),
    ('50000000-0000-4000-8000-000000000002', '20000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'demo-location-002', st_setsrid(st_makepoint(74.87, 31.63), 4326)::geography, 'Amritsar', 'Amritsar', 'fixture_coordinate', 'HIGH', 'validated', true, '{"synthetic":true}'::jsonb),
    ('50000000-0000-4000-8000-000000000003', '20000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'demo-location-003', st_setsrid(st_makepoint(75.58, 31.32), 4326)::geography, 'Jalandhar', 'Jalandhar', 'fixture_coordinate', 'HIGH', 'validated', true, '{"synthetic":true}'::jsonb),
    ('50000000-0000-4000-8000-000000000004', '20000000-0000-4000-8000-000000000004', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'demo-location-004', st_setsrid(st_makepoint(74.95, 30.21), 4326)::geography, 'Bathinda', 'Bathinda', 'fixture_coordinate', 'HIGH', 'validated', true, '{"synthetic":true}'::jsonb),
    ('50000000-0000-4000-8000-000000000005', '20000000-0000-4000-8000-000000000005', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'demo-location-005', st_setsrid(st_makepoint(76.39, 30.34), 4326)::geography, 'Patiala', 'Patiala', 'fixture_coordinate', 'HIGH', 'validated', true, '{"synthetic":true}'::jsonb),
    ('50000000-0000-4000-8000-000000000006', '20000000-0000-4000-8000-000000000006', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'demo-location-006', st_setsrid(st_makepoint(75.56, 31.31), 4326)::geography, 'Jalandhar', 'Jalandhar', 'fixture_coordinate', 'HIGH', 'validated', true, '{"synthetic":true}'::jsonb),
    ('50000000-0000-4000-8000-000000000007', '20000000-0000-4000-8000-000000000007', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'demo-location-007', st_setsrid(st_makepoint(76.71, 30.69), 4326)::geography, 'SAS Nagar', 'SAS Nagar', 'fixture_coordinate', 'HIGH', 'validated', true, '{"synthetic":true}'::jsonb)
on conflict (id) do update set
    location = excluded.location,
    textual_location = excluded.textual_location,
    confidence = excluded.confidence,
    validation_status = excluded.validation_status,
    is_primary = excluded.is_primary,
    provenance = excluded.provenance;

insert into groundtruth.project_geometries (
    id, project_id, data_source_id, pipeline_run_id, external_source_id, geometry,
    geometry_source, geometry_method, confidence, textual_location, validation_status,
    is_primary, provenance
) values
    ('51000000-0000-4000-8000-000000000003', '20000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'demo-geometry-003', st_geomfromtext('LINESTRING(75.56 31.31, 75.58 31.32, 75.60 31.34)', 4326), 'fixture', 'authored_demo_line', 'HIGH', 'Synthetic corridor near Jalandhar', 'validated', true, '{"synthetic":true}'::jsonb),
    ('51000000-0000-4000-8000-000000000006', '20000000-0000-4000-8000-000000000006', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'demo-geometry-006', st_geomfromtext('LINESTRING(75.56 31.31, 75.57 31.32, 75.59 31.33)', 4326), 'fixture', 'authored_demo_line', 'HIGH', 'Synthetic related corridor near Jalandhar', 'validated', true, '{"synthetic":true}'::jsonb),
    ('51000000-0000-4000-8000-000000000007', '20000000-0000-4000-8000-000000000007', '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'demo-geometry-007', st_geomfromtext('LINESTRING(76.65 30.65, 76.71 30.69, 76.75 30.75)', 4326), 'fixture', 'authored_demo_line', 'HIGH', 'Synthetic corridor near SAS Nagar', 'validated', true, '{"synthetic":true}'::jsonb)
on conflict (id) do update set
    geometry = excluded.geometry,
    confidence = excluded.confidence,
    validation_status = excluded.validation_status,
    is_primary = excluded.is_primary,
    provenance = excluded.provenance;

insert into groundtruth.reality_gap_scores (
    id, project_id, pipeline_run_id, score, scoring_version, is_current,
    methodology, provenance, calculated_at
) values
    ('60000000-0000-4000-8000-000000000001', '20000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 18, 'demo-authored-v1', true, '{"kind":"authored_fixture","calibrated":false}'::jsonb, '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('60000000-0000-4000-8000-000000000002', '20000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000002', 57, 'demo-authored-v1', true, '{"kind":"authored_fixture","calibrated":false}'::jsonb, '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('60000000-0000-4000-8000-000000000003', '20000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000002', 63, 'demo-authored-v1', true, '{"kind":"authored_fixture","calibrated":false}'::jsonb, '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('60000000-0000-4000-8000-000000000004', '20000000-0000-4000-8000-000000000004', '00000000-0000-4000-8000-000000000002', 71, 'demo-authored-v1', true, '{"kind":"authored_fixture","calibrated":false}'::jsonb, '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('60000000-0000-4000-8000-000000000005', '20000000-0000-4000-8000-000000000005', '00000000-0000-4000-8000-000000000002', 76, 'demo-authored-v1', true, '{"kind":"authored_fixture","calibrated":false}'::jsonb, '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('60000000-0000-4000-8000-000000000006', '20000000-0000-4000-8000-000000000006', '00000000-0000-4000-8000-000000000002', 68, 'demo-authored-v1', true, '{"kind":"authored_fixture","calibrated":false}'::jsonb, '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('60000000-0000-4000-8000-000000000007', '20000000-0000-4000-8000-000000000007', '00000000-0000-4000-8000-000000000002', 89, 'demo-authored-v1', true, '{"kind":"authored_fixture","calibrated":false}'::jsonb, '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z')
on conflict (project_id, scoring_version) do update set
    score = excluded.score,
    is_current = excluded.is_current,
    methodology = excluded.methodology,
    provenance = excluded.provenance,
    calculated_at = excluded.calculated_at;

insert into groundtruth.anomaly_component_scores (
    id, project_id, pipeline_run_id, component, normalized_score, weight,
    contribution, model_version, evidence, computed_at
) values
    ('80000000-0000-4000-8000-000000000001', '20000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'procurement', 18, 0.2, 3.6, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000002', '20000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'network', 14, 0.2, 2.8, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000003', '20000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'temporal', 22, 0.2, 4.4, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000004', '20000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'physical', 20, 0.2, 4.0, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000005', '20000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'spatial', 10, 0.2, 2.0, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000006', '20000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000002', 'procurement', 84, 0.2, 16.8, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000007', '20000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000002', 'network', 39, 0.2, 7.8, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000008', '20000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000002', 'temporal', 36, 0.2, 7.2, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000009', '20000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000002', 'physical', 31, 0.2, 6.2, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000010', '20000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000002', 'spatial', 20, 0.2, 4.0, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000011', '20000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000002', 'procurement', 48, 0.2, 9.6, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000012', '20000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000002', 'network', 91, 0.2, 18.2, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000013', '20000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000002', 'temporal', 34, 0.2, 6.8, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000014', '20000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000002', 'physical', 29, 0.2, 5.8, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000015', '20000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000002', 'spatial', 27, 0.2, 5.4, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000016', '20000000-0000-4000-8000-000000000004', '00000000-0000-4000-8000-000000000002', 'procurement', 41, 0.2, 8.2, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000017', '20000000-0000-4000-8000-000000000004', '00000000-0000-4000-8000-000000000002', 'network', 33, 0.2, 6.6, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000018', '20000000-0000-4000-8000-000000000004', '00000000-0000-4000-8000-000000000002', 'temporal', 94, 0.2, 18.8, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000019', '20000000-0000-4000-8000-000000000004', '00000000-0000-4000-8000-000000000002', 'physical', 79, 0.2, 15.8, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000020', '20000000-0000-4000-8000-000000000004', '00000000-0000-4000-8000-000000000002', 'spatial', 31, 0.2, 6.2, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000021', '20000000-0000-4000-8000-000000000005', '00000000-0000-4000-8000-000000000002', 'procurement', 37, 0.2, 7.4, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000022', '20000000-0000-4000-8000-000000000005', '00000000-0000-4000-8000-000000000002', 'network', 28, 0.2, 5.6, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000023', '20000000-0000-4000-8000-000000000005', '00000000-0000-4000-8000-000000000002', 'temporal', 86, 0.2, 17.2, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000024', '20000000-0000-4000-8000-000000000005', '00000000-0000-4000-8000-000000000002', 'physical', 96, 0.2, 19.2, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000025', '20000000-0000-4000-8000-000000000005', '00000000-0000-4000-8000-000000000002', 'spatial', 19, 0.2, 3.8, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000026', '20000000-0000-4000-8000-000000000006', '00000000-0000-4000-8000-000000000002', 'procurement', 46, 0.2, 9.2, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000027', '20000000-0000-4000-8000-000000000006', '00000000-0000-4000-8000-000000000002', 'network', 52, 0.2, 10.4, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000028', '20000000-0000-4000-8000-000000000006', '00000000-0000-4000-8000-000000000002', 'temporal', 51, 0.2, 10.2, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000029', '20000000-0000-4000-8000-000000000006', '00000000-0000-4000-8000-000000000002', 'physical', 44, 0.2, 8.8, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000030', '20000000-0000-4000-8000-000000000006', '00000000-0000-4000-8000-000000000002', 'spatial', 95, 0.2, 19.0, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000031', '20000000-0000-4000-8000-000000000007', '00000000-0000-4000-8000-000000000002', 'procurement', 82, 0.2, 16.4, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000032', '20000000-0000-4000-8000-000000000007', '00000000-0000-4000-8000-000000000002', 'network', 77, 0.2, 15.4, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000033', '20000000-0000-4000-8000-000000000007', '00000000-0000-4000-8000-000000000002', 'temporal', 93, 0.2, 18.6, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000034', '20000000-0000-4000-8000-000000000007', '00000000-0000-4000-8000-000000000002', 'physical', 91, 0.2, 18.2, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'),
    ('80000000-0000-4000-8000-000000000035', '20000000-0000-4000-8000-000000000007', '00000000-0000-4000-8000-000000000002', 'spatial', 69, 0.2, 13.8, 'demo-authored-v1', '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z')
on conflict (project_id, component, model_version) do update set
    normalized_score = excluded.normalized_score,
    weight = excluded.weight,
    contribution = excluded.contribution,
    evidence = excluded.evidence,
    computed_at = excluded.computed_at;

insert into groundtruth.anomaly_explanations (
    id, reality_gap_score_id, component, code, severity, message, evidence, sort_order
) values
    ('70000000-0000-4000-8000-000000000001', '60000000-0000-4000-8000-000000000001', 'multi_view', 'EVIDENCE_STREAMS_ALIGNED', 0.18, 'Administrative and synthetic physical timelines are broadly aligned.', '{"synthetic":true}'::jsonb, 1),
    ('70000000-0000-4000-8000-000000000002', '60000000-0000-4000-8000-000000000002', 'procurement', 'SINGLE_BID_SHORT_WINDOW', 0.84, 'The synthetic tender has one bidder and a short award window relative to peers.', '{"synthetic":true,"bidderCount":1,"tenderDurationDays":7}'::jsonb, 1),
    ('70000000-0000-4000-8000-000000000003', '60000000-0000-4000-8000-000000000003', 'network', 'RECURRING_BIDDER_GROUP', 0.91, 'A recurring synthetic bidder group appears unusually often around this supplier.', '{"synthetic":true}'::jsonb, 1),
    ('70000000-0000-4000-8000-000000000004', '60000000-0000-4000-8000-000000000004', 'temporal', 'ACTIVITY_FOLLOWS_EXECUTION', 0.94, 'Synthetic physical activity begins well after the declared execution window.', '{"synthetic":true,"offsetDays":173}'::jsonb, 1),
    ('70000000-0000-4000-8000-000000000005', '60000000-0000-4000-8000-000000000005', 'physical', 'LITTLE_DETECTABLE_CHANGE', 0.96, 'Synthetic observations show little detectable change during declared execution.', '{"synthetic":true}'::jsonb, 1),
    ('70000000-0000-4000-8000-000000000006', '60000000-0000-4000-8000-000000000006', 'spatial', 'SUBSTANTIAL_GEOGRAPHIC_OVERLAP', 0.95, 'The synthetic footprint substantially overlaps a similar nearby contract.', '{"synthetic":true,"overlapRatio":0.78}'::jsonb, 1),
    ('70000000-0000-4000-8000-000000000007', '60000000-0000-4000-8000-000000000007', 'multi_view', 'MULTI_VIEW_DIVERGENCE', 0.93, 'Multiple synthetic evidence streams diverge and warrant high-priority review.', '{"synthetic":true,"componentCount":5}'::jsonb, 1)
on conflict (reality_gap_score_id, code) do update set
    severity = excluded.severity,
    message = excluded.message,
    evidence = excluded.evidence,
    sort_order = excluded.sort_order;

insert into groundtruth.procurement_features (
    id, project_id, pipeline_run_id, feature_version, contract_value,
    tender_duration_days, bidder_count, single_bid, repeated_supplier_rate,
    supplier_agency_share, comparable_value_robust_z, provenance, computed_at
) values (
    '90000000-0000-4000-8000-000000000001',
    '20000000-0000-4000-8000-000000000002',
    '00000000-0000-4000-8000-000000000002',
    'demo-features-v1', 3260000, 7, 1, true, 0.68, 0.54, 2.71,
    '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'
)
on conflict (project_id, feature_version) do update set
    bidder_count = excluded.bidder_count,
    single_bid = excluded.single_bid,
    comparable_value_robust_z = excluded.comparable_value_robust_z,
    provenance = excluded.provenance;

insert into groundtruth.graph_features (
    id, organization_id, pipeline_run_id, feature_version, degree, weighted_degree,
    pagerank, community_id, repeated_cobid_count, agency_concentration, provenance, computed_at
) values (
    '90000000-0000-4000-8000-000000000002',
    '11000000-0000-4000-8000-000000000003',
    '00000000-0000-4000-8000-000000000002',
    'demo-graph-v1', 18, 31, 0.0821, 'demo-community-4', 12, 0.73,
    '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'
)
on conflict (organization_id, feature_version) where organization_id is not null do update set
    degree = excluded.degree,
    weighted_degree = excluded.weighted_degree,
    pagerank = excluded.pagerank,
    repeated_cobid_count = excluded.repeated_cobid_count,
    provenance = excluded.provenance;

insert into groundtruth.satellite_observations (
    id, project_id, pipeline_run_id, provider_key, external_source_id,
    observation_start, observation_end, feature_name, feature_value,
    quality_score, cloud_fraction, coverage_fraction, pipeline_version, provenance
) values
    ('90000000-0000-4000-8000-000000000003', '20000000-0000-4000-8000-000000000005', '00000000-0000-4000-8000-000000000002', 'demo-satellite', 'demo-obs-005-a', '2024-06-01', '2024-06-30', 'changed_pixel_fraction', 0.03, 0.92, 0.08, 0.98, 'demo-satellite-v1', '{"synthetic":true}'::jsonb),
    ('90000000-0000-4000-8000-000000000004', '20000000-0000-4000-8000-000000000005', '00000000-0000-4000-8000-000000000002', 'demo-satellite', 'demo-obs-005-b', '2025-01-01', '2025-01-31', 'changed_pixel_fraction', 0.04, 0.90, 0.10, 0.97, 'demo-satellite-v1', '{"synthetic":true}'::jsonb)
on conflict (project_id, provider_key, observation_start, observation_end, feature_name, pipeline_version)
do update set
    feature_value = excluded.feature_value,
    quality_score = excluded.quality_score,
    provenance = excluded.provenance;

insert into groundtruth.physical_change_events (
    id, project_id, pipeline_run_id, event_date, event_type, magnitude,
    confidence, detection_method, pipeline_version, evidence
) values (
    '90000000-0000-4000-8000-000000000005',
    '20000000-0000-4000-8000-000000000004',
    '00000000-0000-4000-8000-000000000002',
    '2024-09-21', 'first_meaningful_change', 0.81, 0.93,
    'demo_authored_change_point', 'demo-temporal-v1', '{"synthetic":true}'::jsonb
)
on conflict (project_id, event_date, event_type, pipeline_version) do update set
    magnitude = excluded.magnitude,
    confidence = excluded.confidence,
    evidence = excluded.evidence;

insert into groundtruth.temporal_features (
    id, project_id, pipeline_run_id, feature_version, first_meaningful_change_at,
    major_change_point_at, peak_activity_at, activity_start_offset_days,
    change_during_execution, pre_start_change, cluster_id, cluster_description,
    cluster_distance, provenance, computed_at
) values (
    '90000000-0000-4000-8000-000000000006',
    '20000000-0000-4000-8000-000000000004',
    '00000000-0000-4000-8000-000000000002',
    'demo-temporal-v1', '2024-09-21', '2024-10-15', '2024-12-01', 173,
    0.31, 0.02, 'demo-cluster-delayed', 'Delayed synthetic physical activity',
    2.84, '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'
)
on conflict (project_id, feature_version) do update set
    first_meaningful_change_at = excluded.first_meaningful_change_at,
    activity_start_offset_days = excluded.activity_start_offset_days,
    cluster_id = excluded.cluster_id,
    cluster_description = excluded.cluster_description,
    provenance = excluded.provenance;

insert into groundtruth.spatial_overlap_edges (
    id, project_a_id, project_b_id, geometry_a_id, geometry_b_id,
    pipeline_run_id, feature_version, relation_types,
    intersection_area_m2, union_area_m2, overlap_ratio, hausdorff_distance_m,
    minimum_distance_m, input_confidence, review_status, semantic_similarity,
    provenance, computed_at
) values (
    '90000000-0000-4000-8000-000000000007',
    '20000000-0000-4000-8000-000000000003',
    '20000000-0000-4000-8000-000000000006',
    '51000000-0000-4000-8000-000000000003',
    '51000000-0000-4000-8000-000000000006',
    '00000000-0000-4000-8000-000000000002',
    'demo-spatial-v1', array['high_overlap', 'near_duplicate_footprint']::text[],
    182400, 233800, 0.780154, 46.2, 0, 'HIGH', 'unreviewed', 0.88,
    '{"synthetic":true}'::jsonb, '2026-01-15T00:00:00Z'
)
on conflict (project_a_id, project_b_id, feature_version) do update set
    geometry_a_id = excluded.geometry_a_id,
    geometry_b_id = excluded.geometry_b_id,
    relation_types = excluded.relation_types,
    intersection_area_m2 = excluded.intersection_area_m2,
    union_area_m2 = excluded.union_area_m2,
    overlap_ratio = excluded.overlap_ratio,
    minimum_distance_m = excluded.minimum_distance_m,
    input_confidence = excluded.input_confidence,
    review_status = excluded.review_status,
    semantic_similarity = excluded.semantic_similarity,
    provenance = excluded.provenance;

commit;
