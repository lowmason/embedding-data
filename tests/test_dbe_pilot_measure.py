import json

import pytest

from embedding_data import dbe_pilot_measure as measure
from embedding_data import dbe_pilot_review as review
from embedding_data import dbe_pilot_source as source

REFERENCE = 'Long-distance hauling of frozen seafood in reefer trailers.'


def refs():
    return measure.References(
        nodes={
            '484': 'Transportation',
            '484110': 'Local freight',
            '484230': 'Specialized freight',
        },
        native={(2017, '484230'), (2017, '484110')},
        links={(2017, '484230'): {'484230', '484110'}, (2017, '484110'): {'484230'}},
        full_links={(2017, '484110', '484230'): 'census:full'},
        entries=[{'reference_id': 'definition', 'text': REFERENCE}],
        receipt={},
    )


def prepared_fixture():
    texts = [
        'Freight of frozen produce across state lines',
        'Moving chilled produce between states in insulated trailers',
        'Long distance tanker loads of perishable dairy',
        REFERENCE,
        'Long-distance hauling of frozen seafood in reefer trailers daily.',
        'All kinds of freight',
        'Our tractor trailers move frozen cargo across the country',
        'Cross-country hauls of refrigerated seafood in semi trucks',
    ]
    prepared = review.PreparedReview(
        rows=[],
        entries=[],
        linkage=[],
        assignments=[],
        items={f'i{i}': text for i, text in enumerate(texts)},
        receipt={},
    )
    annotations = {}
    for i, text in enumerate(texts):
        row_id, item_id = f'r{i}', f'i{i}'
        prepared.rows.append({'row_id': row_id, 'description': text})
        prepared.assignments.append(
            {'row_id': row_id, 'item_id': item_id, 'description_key': review.exact_key(text)}
        )
        prepared.linkage.append(
            {
                'row_id': row_id,
                'firm_group_id': row_id if i != 6 else None,
                'status': 'confirmed' if i != 6 else 'possible',
            }
        )
        prepared.entries.append(
            {
                'row_id': row_id,
                'ordinal': 1,
                'kind': 'naics',
                'native_code': '484110' if i == 6 else '484230',
                'native_edition': [2022, None, 2017, 2022, 2022, 2022, 2017, 2022][i],
                'source_title': 'Certified work title',
                'authority': source.PARTNERS,
                'evidence': 'certification fixture',
            }
        )
        annotations[item_id] = {
            'outcome': 'exact' if i != 5 else 'broader',
            'code': '484230' if i != 5 else '484',
        }
    prepared.entries.append(dict(prepared.entries[0], ordinal=2, native_code='484110'))
    prepared.entries[-2]['kind'] = 'ny_work'
    return prepared, review.FrozenReview(annotations, {})


def test_certification_is_only_verification_of_frozen_exact_labels(tmp_path):
    prepared, frozen = prepared_fixture()
    evidence = tmp_path / 'evidence.json'
    evidence.write_text(json.dumps({'edition_records': [], 'copy_decisions': []}))
    units = measure.verify_units(prepared, frozen, refs(), evidence)
    assert [unit.outcome for unit in units[:6]] == ['exact'] * 5 + ['broader']
    assert [unit.verified for unit in units] == [
        True,
        False,
        False,
        False,
        False,
        False,
        True,
        False,
    ]
    assert [unit.primary_failure for unit in units[1:5]] == [
        'edition_unresolved',
        'mapping_unsupported',
        'reference_copy',
        'copy_unresolved',
    ]
    assert units[6].firm_group_id is None
    assert units[6].support[0]['mapping_evidence'] == ['census:full']
    assert units[7].primary_failure == 'certification_absent'


def test_copy_threshold_equivalence_and_short_punctuation():
    assert measure.copy_score('AB-c', 'ab c') == 1.0
    assert measure.copy_score('abcdefghij', 'abcdefghijkb') == 0.8
    assert measure.copy_score('abcdefghij', 'abcdefghijkbc') < 0.8
    texts = {'a': 'abcdefghij', 'b': 'abcdefghijkb', 'c': 'ab c', 'd': 'nomatch'}
    indexed = measure.CopyIndex(texts)
    for query in (*texts.values(), 'AB-C', 'abcdefghijkbc'):
        expected = {
            name: score
            for name, text in texts.items()
            if (score := measure.copy_score(query, text)) >= 0.8
        }
        assert indexed.matches(query) == expected


def test_frozen_receipt_checked_before_certified_join(tmp_path):
    work = tmp_path / 'work'
    frozen = work / 'frozen'
    frozen.mkdir(parents=True)
    (frozen / 'review.json').write_text('{}')
    with pytest.raises(ValueError, match='frozen review pin mismatch'):
        review.load_frozen(work, '0' * 64)


def make_references(tmp_path, root):
    import polars as pl
    from code_fixtures import write_xlsx

    from embedding_data import target_io
    from embedding_data.manifest import sha256_file

    codes = root / 'derived/codes/fixture-codes'
    codes.mkdir(parents=True)
    node = pl.DataFrame(
        {
            'vintage': [2022] * 3,
            'code': ['484', '484110', '484230'],
            'title': ['Transportation', 'Local freight', 'Specialized freight'],
        }
    )
    node.write_parquet(codes / 'naics_nodes.parquet')
    node.with_columns(pl.lit(2017).alias('vintage')).write_parquet(
        codes / 'naics_native_nodes.parquet',
    )
    pl.DataFrame(
        {
            'source_vintage': [2017],
            'target_vintage': [2022],
            'source_code': ['484110'],
            'target_code': ['484230'],
        }
    ).write_parquet(codes / 'naics_concordance.parquet')
    target_io.write_json(
        codes / 'inputs.json', {'run_id': 'fixture-codes', 'schema_version': 'codes-ita-v1'}
    )
    target_io.write_json(
        codes / 'outputs.json',
        target_io.inventory(codes, ['inputs.json', *measure.CODE_FILES]),
    )
    projection = tmp_path / 'projection.jsonl'
    source.write_jsonl(
        projection,
        [
            {
                'reference_id': f'census:{code}',
                'code': code,
                'vintage': 2022,
                'kind': 'definition',
                'source_locator': 'fixture:page1',
                'text': text,
            }
            for code, text in zip(
                ('484110', '484230'),
                ('City delivery of general cargo', REFERENCE),
                strict=True,
            )
        ],
    )
    manual, index = tmp_path / 'manual.pdf', tmp_path / 'index.xlsx'
    manual.write_bytes(b'manual fixture')
    write_xlsx(
        index,
        [
            ['NAICS22', 'INDEX ITEM DESCRIPTION'],
            ['484230', 'Rail terminal lighting maintenance'],
        ],
        sheet='2022NAICS',
    )
    references = tmp_path / 'references.json'
    target_io.write_json(
        references,
        {
            'codes_run': 'fixture-codes',
            'fixture_index_rows': 1,
            'codes_outputs_sha256': sha256_file(codes / 'outputs.json'),
            'members': {
                role: {
                    'path': str(file),
                    'sha256': sha256_file(file),
                    'size': file.stat().st_size,
                    'source_locator': 'fixture',
                    'use_scope': 'fixture review',
                }
                for role, file in [
                    ('manual', manual),
                    ('index', index),
                    ('projection', projection),
                ]
            },
        },
    )
    return references, sha256_file(references)


def test_select_references_reads_detached_stage4_table_records(tmp_path):
    root = tmp_path / 'data'
    reference_file, pin = make_references(tmp_path, root)
    references = measure.select_references(root, reference_file, pin)
    assert references.leaves == ['484110', '484230']
    assert any(
        entry['text'] == 'Rail terminal lighting maintenance' and entry['kind'] == 'index'
        for entry in references.entries
    )
    directory = root / 'derived/codes/fixture-codes'
    (directory / 'naics_native_nodes.parquet').write_bytes(b'tampered')
    with pytest.raises(ValueError, match='pinned NAICS table differs'):
        measure.select_references(root, reference_file, pin)


def test_edition_without_pinned_publisher_evidence_cannot_verify(tmp_path):
    prepared, frozen = prepared_fixture()
    evidence = tmp_path / 'evidence.json'
    evidence.write_text(
        json.dumps(
            {
                'edition_records': [
                    {
                        'row_id': 'r1',
                        'ordinal': 1,
                        'vintage': 2022,
                        'locator': 'inferred from the same numeric code',
                    }
                ],
                'copy_decisions': [],
            }
        )
    )
    with pytest.raises(ValueError, match='edition evidence lacks a pinned publisher artifact'):
        measure.verify_units(prepared, frozen, refs(), evidence)
