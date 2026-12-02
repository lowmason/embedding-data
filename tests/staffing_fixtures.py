'''Synthetic observed staffing products for the judge, written only beneath tmp_path.'''

import hashlib
from dataclasses import asdict

import polars as pl

from embedding_data import target_io
from embedding_data.acs_mapping_contract import lookup_id
from embedding_data.acs_target_contract import (
    PRODUCTS,
    REPLICATE_SCHEMA,
    SCHEMA_VERSION,
    STAT_KEY_COLUMNS,
    SUPPORT_SCHEMA,
    UNIT_SCHEMA,
)
from embedding_data.staffing_evidence import (
    PAYLOAD_MEMBERS,
    PRODUCT_ID,
    FixtureApproval,
    FixtureSource,
    FrozenIdentity,
    OpeningRequest,
    open_staffing_evidence,
)
from embedding_data.target_contract import TARGET_SCHEMA

PRODUCT = next(p for p in PRODUCTS if p.product_id == PRODUCT_ID)
RUN = 'staffing-fixture-v1'


def unit_row(role, token):
    system, year = ('naics', 2022) if role == 'industry' else ('soc', 2018)
    scheme = f'{system}{year}'
    census = f'0{token}'
    identifier = lookup_id([system, scheme, census, token])
    kind = f'acs_{role}_category'
    return dict(
        unit_type=kind,
        unit=f'feature:{kind}:{identifier}',
        kind='observed_code',
        code_system=system,
        code_source_scheme=scheme,
        code_native_vintage=year,
        code_code_lookup_id=identifier,
        code_paired_census_code=census,
        code_source_token=token,
    )


def typed(unit):
    return unit['unit_type'], unit['unit']


class StaffingFixture:
    def __init__(self):
        self.targets = []
        self.support = []
        self.units = {}
        self.replicates = []

    def cell(self, industry='11', occupation='21', value=0.5, se=0.15, count=1):
        a, b = unit_row('industry', industry), unit_row('occupation', occupation)
        self.units.update({typed(a): a, typed(b): b})
        point = dict(
            source='acs',
            family=PRODUCT.family,
            unit_a_type=a['unit_type'],
            unit_a=a['unit'],
            unit_b_type=b['unit_type'],
            unit_b=b['unit'],
            measure='forward_share',
            sample_set=PRODUCT.sample_set,
            vintage=PRODUCT.vintage,
            universe='civilian_employed:strict',
            value=value,
            se=se,
            se_method='none' if se is None else 'replicate',
            n_unweighted=count,
            n_weighted=value * 200,
            flags=['size_gate_pending'],
        )
        self.targets.append(point)
        key = {c: point[c] for c in STAT_KEY_COLUMNS if c != 'view'} | {'view': 'observed'}
        status = 'undefined_replicates' if se is None else 'defined'
        self.support.append(
            dict(
                **key,
                product_id=PRODUCT_ID,
                pool_divisor=2,
                record_kind='cell',
                component_year=0,
                n_unweighted=count,
                denominator_n_unweighted=10,
                cell_mass=value * 200,
                denominator_mass=200.0,
                point_status='defined',
                se_status=status,
                se_reason=status if se is None else None,
                undefined_replicates=[1] if se is None else [],
                flags=['size_gate_pending'],
            )
        )
        return key

    def open(self, tmp_path, alter_report=lambda report: None):
        report = dict(
            schema_version=SCHEMA_VERSION,
            run_id=RUN,
            products=[dict(product=asdict(PRODUCT), target_rows=len(self.targets))],
        )
        alter_report(report)
        target_io.write_json(tmp_path / 'report.json', report)
        for name, rows, schema in [
            ('targets_observed', self.targets, TARGET_SCHEMA),
            ('target_support', self.support, SUPPORT_SCHEMA),
            ('target_units', list(self.units.values()), UNIT_SCHEMA),
            ('replicate_estimates', self.replicates, REPLICATE_SCHEMA),
        ]:
            pl.DataFrame(rows, schema=schema).write_parquet(tmp_path / f'{name}.parquet')
        target_io.write_json(
            tmp_path / 'outputs.json', target_io.inventory(tmp_path, list(PAYLOAD_MEMBERS))
        )
        data = {
            name: (tmp_path / name).read_bytes() for name in (*PAYLOAD_MEMBERS, 'outputs.json')
        }
        frozen = FrozenIdentity(*('a' * 64 for _ in range(6)), 'synthetic-fit')
        request = OpeningRequest(
            'fixture',
            'synthetic-protocol',
            'fixture.md',
            'a' * 40,
            'judge_only',
            PRODUCT_ID,
            'forward_share',
            RUN,
            frozenset(PAYLOAD_MEMBERS),
            hashlib.sha256(data['outputs.json']).hexdigest(),
            frozen,
        )
        return open_staffing_evidence(
            request, FixtureApproval(request), FixtureSource(data), lambda _: None
        )
