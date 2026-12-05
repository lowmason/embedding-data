'''Attribute aggregate uses to ordered samples and their authenticated delivery DDI.'''

import re

from embedding_data.stage13_inputs import PinnedDelivery, PinnedRun

COLLECTIONS = {'usa': ('16.0', '10.18128/D010.V16.0'), 'cps': ('13.0', '10.18128/D030.V13.0')}
USES = {
    'acs_r5': {'annual_selection': ('acs/core',), 'migration_2024': ('acs/core',)},
    'cps_flows': {'monthly_flows': ('cps/monthly',), 'asec_evidence': ('cps/asec',)},
    'acs_profiles': {'annual_profiles': ('acs/core',), 'annual_selection': ('acs/core',)},
    'cps_sections': {
        'asec_native': ('cps/asec',),
        'monthly_native': ('cps/monthly',),
        'sector_major': ('acs/core', 'cps/monthly'),
        'paired_staffing': ('acs/core', 'cps/monthly'),
    },
    'ipums': {
        'five_year_full': ('acs/five_year',),
        'five_year_recent': ('acs/five_year',),
        'vintage_disposition': ('acs/vintage',),
    },
    'mapping': {'five_year_mapping': ('acs/five_year',), 'vintage_mapping': ('acs/vintage',)},
}


def compile_citations(runs: dict[str, PinnedRun], deliveries: dict[str, PinnedDelivery]) -> dict:
    uses = []
    for key, roles in USES.items():
        for role, profiles in roles.items():
            for profile in profiles:
                delivery = deliveries[profile]
                collection = delivery.definition['collection']
                version, doi = COLLECTIONS[collection]
                citation = delivery.ddi['citation']
                found = re.findall(r'10\.18128/D\d+\.V\d+\.\d+', citation or '', re.I)
                if [v.upper() for v in found] != [doi.upper()] or not re.search(
                    rf'\bversion\s+{re.escape(version)}(?![0-9])', citation, re.I
                ):
                    raise ValueError('unexpected authenticated collection DOI')
                (xml,) = [r for r in delivery.raw_citations if r['path'].endswith('.xml')]
                samples = list(delivery.samples) if role != 'migration_2024' else ['us2024a']
                providers = ['U.S. Census Bureau']
                if collection == 'cps':
                    providers.append('U.S. Bureau of Labor Statistics')
                uses.append(
                    {
                        'publication': key,
                        'run_id': runs[key].run_id,
                        'outputs_sha256': runs[key].pin,
                        'profile': profile,
                        'collection': collection,
                        'version': version,
                        'doi': doi,
                        'citation': citation,
                        'providers': providers,
                        'delivery_id': delivery.delivery_id,
                        'samples': samples,
                        'role': role,
                        'xml': {k: xml[k] for k in ('path', 'size', 'sha256')},
                    }
                )
    return {'schema': 'stage13-citations-v1', 'uses': uses}
