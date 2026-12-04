'''Bind the Stage 12 feature and migration rules to their delivered DDI evidence.'''

import hashlib
import json

from embedding_data import acs_target_rules, cps_flow_inputs, worker_profile_references

VERSION = 'worker-profile-rules-v1'

# Digest the exact field title, decimal exponent and complete released code/label dictionary.
# Each registry records those labels and their variable locators in readable form.
DOMAIN_DIGESTS = {
    'acs/core': {
        'SEX': 'b046be87778b80b46223a48e71eb597946eefd50f90480338133aa5631c9f7e2',
        'AGE': '61ab26d8860ea6650e08c261dd18da5a7489f2d8b0a8c1567fbf1873365c2fdd',
        'EDUCD': 'c4100491462c38fe7855f3e4dafdee7cf09aeddea86e096be984b28ae350d367',
        'DEGFIELD': '51121951d3eea232fb5fb02ebb1e2f4918e39ebd81ed4932378b8714aa01e277',
        'DEGFIELD2': '9f150d99a9c2f68a111e62d3105178eb44166f2948b592b70966764f569b4e10',
        'EMPSTATD': 'd0d269eaea61f54f7bcafab32108e30baa6ad3eec1b68ccaae1b62ea9577ae37',
        'CLASSWKRD': 'b9fdf9c04221838f579f52b762ea53528096123b92cb586ce6b9ec4586331b23',
        'WKSWORK2': '9b53c44c6a6a05e775717959f52333a1fe22820593a38af78ec7578492d4a3d1',
        'UHRSWORK': 'aac2f287476ae1dc64a5d3a9ea13e58cc481d6722056ee8de75e55d7ff182772',
        'INCWAGE': '104f5c5ccf50c7fe6a2c604db782721c8b8e4c4ed61b6bda65397b8973a90d40',
        'INCWAGE_CPIU_2010': '232295cfc911df5d1f4d383cdf647e921771d531e09d34dc7f49c9b45cf841af',
        'QAGE': 'ef7a4eca770d76f50911600e8b5aed38e3ffa4248d28ce452ce8f411f38a6770',
        'QSEX': 'f5f528c29887ada89d8ade0ec3fc63d5b36f0732bbcc3f8e61317935549d1ffb',
        'QEDUC': 'dbf1e0e04875994674cbbc5273bfbf6ab1d1adf102c4ada6c9c133e56d56c3fc',
        'QDEGFIELD': 'a883c83b7316fde01951bee0d491871a04ed55b9f7f96598673cb1ef08e2b531',
        'QCLASSWK': 'b7e839ce4f86fa090499eff450e64ca63ed279debd39f0b05ae6bcc373da5ebf',
        'QEMPSTAT': '9ab51a4d13a45c80da1242d507f59907b6c885865b9e348a35960c5e7e461cbc',
        'QIND': '43657cc8b65ea98b092786e300b0553ef42ea841ff37b2c6e0870acef319626b',
        'QOCC': '4fb76a958319641c5fdf4d5fda8310c107b24ff3bd7739fbe3661952a29630f8',
        'QUHRSWOR': '3b033c39152aa49527672077484b6c11c7fc6242f63e284b8c36776598511cc1',
        'QWKSWORK2': 'e0cf916059de576fa95c7f0f47eec5b30f3aacd250eedd8e480a1ae2bc91572c',
        'QINCWAGE': 'de539d2fadb1de99ec79a36a513d870ac60f3f1adc3e0e704e74ef2107077643',
    },
    'cps/monthly': {
        'MISH': '4e136b010f3e3f223f70bfbba91ff28f2aede8fe0743e46b0c6a650c94834fd6',
        'EARNWEEK2': 'de0ff562d37e36f5a7d584f41c4084a1dbea0b7a1b428cbe680735e1b8e60228',
        'HOURWAGE2': 'b9cc903c4a02e523571c114c516ac4ec5e329041f82ed0139b2f9a0086cc297b',
        'AGE': 'da7e64efe095b41dd7eb4464e636d617a74ffd432e6804cbce0335832f7583d4',
        'SEX': 'f67b6a76b853012011578f575f8c382aed9fe1e590a9ba3dfa928f9bb9dcec5d',
        'QAGE': '4fe27619a6bb359a11c19c450af8867428cd9c3dee6153146b80c3938f62fb1a',
        'QSEX': '69a27e1d1b2034c8aa55efe4a9aea4df5d508ac004df0f849a9ae47b42b6d22f',
        'EMPSTAT': 'c151c07cca59990772ace26079dabb644a58bd33dbab0a205610d9b7815304fe',
        'UHRSWORK1': '3659be473036fb74ed518a935c5141c9e9ff3228ed3cb2542e2d397a212d28b2',
        'QUHRSWORK1': '2bd48d9a8843ed8326776461e0e80a0f428c4c43f2c2f4c390e949b0d67f69a9',
        'QEMPSTAT': '977700ca7238362e803a22ee97d2b4eb9c1b96fbe2f447e8b5964a7c63494ef4',
        'QIND': '83e2633cb37d810e25ae85489a4db330b96bb7334cbe93b275243e435beb34a9',
        'QOCC': 'da45828d2a9f1fc4208cbca9a22edb027437d3ad8cdbaae7087d7d0d83c1ebc0',
        'EDUC': 'db4a9360388729b2176a853e1ce5986cd7a515296dc0cfbc89a66cd944a44eb1',
        'QEDUC': '276cdb0d3f7ffa16af8198e41d4e175a6d62d43df8ad64a363d44c015247d1f5',
        'QEARNWEE': '3d582155da6f6725da80631b5e67c5e33f186623f6f473109aafaabef1e8faf8',
        'PAIDHOUR': 'a3a0021beaaf37910ef121f10dfe6f5a7e4fc5bbd9eee54d1c95c573f4dfa35d',
        'ELIGORG': 'f5b838b5bc7f5c8ff1e84ae2b84eb9678befd5b358d93b2e1f0aa83126f0d374',
        'QHOURWAG': 'f8886f9068245decbec91ed419182c283058500f108fb42e56c1d41cfcaaf9ae',
        'QPAIDHOU': 'b563bd60f8264e8c16e2dcd19f82d4548c35aa527a13786de3d1835692cb20ca',
    },
    'cps/asec': {
        'STATEFIP': '4fc3424fa4a260a0da2e7fd13138f9561a59978d766573d0ce9cf4d36309b590',
        'AGE': 'da7e64efe095b41dd7eb4464e636d617a74ffd432e6804cbce0335832f7583d4',
        'MIGSTA1': '3b9976086d7efa39b5b49179fc0be3067431546039613030aed5143365c22088',
        'WHYMOVE': '9a49f1014a8f2d9098af9d5661d2ba154d9eaccf59ef5eb965db6d622a5b6525',
        'MIGRATE1': '3bac49be46822dad3d20e04c2068d6bef81a116b8033191b7787342e5ada7155',
        'QMIGRAT1': 'a079106071d3d29718a8551ece841d0122962151d14055ac03a587224fe48077',
        'QMIGST1B': 'a83e22edd5ea25446e237a066d52f42be7d3c79575c716cb07c2aad4fcd3d7da',
        'QWHYMOVE': 'b68315a4e383d8907c321a49e4f8d637fe8ad19bc7165d69fa3383fe5e68525b',
        'QMIGRAT1G': 'bcac75255744d56442918eca5f842c745faa1d7b3d5c2344952bffa2b2321893',
    },
}

# Field, evidence, published unit and applicability. A field's flag is evaluated only after
# substantive applicability. A degree slot and the wage amount each have their own denominator.
FEATURES = {
    'acs/core': {
        'EDUCD': (['QEDUC'], 'released category', 'usable detailed education'),
        'SEX': (['QSEX'], 'released category', 'usable sex'),
        'AGE': (['QAGE'], 'years', 'valid released age'),
        'DEGFIELD': (['QDEGFIELD'], 'released category', 'valid first degree field'),
        'DEGFIELD2': (['QDEGFIELD'], 'released category', 'valid second degree field'),
        'INCWAGE_CPIU_2010': (['QINCWAGE'], '2010 CPI-U dollars', 'usable raw INCWAGE'),
        'UHRSWORK': (['QUHRSWOR'], 'hours per week', 'released usual weekly hours'),
        'WKSWORK2': (['QWKSWORK2'], 'ordered weeks band', 'worked in the past 12 months'),
    },
    'cps/monthly': {
        'EDUC': (['QEDUC'], 'released category', 'usable education in earner study'),
        'SEX': (['QSEX'], 'released category', 'usable sex in earner study'),
        'AGE': (['QAGE'], 'years', 'age 16 or older in earner study'),
        'EARNWEEK2': (['QEARNWEE'], 'nominal cents per week', 'eligible weekly earnings'),
        'HOURWAGE2': (['QHOURWAG', 'QPAIDHOU'], 'nominal cents per hour', 'PAIDHOUR=2'),
        'UHRSWORK1': (['QUHRSWORK1'], 'main-job hours per week', 'numeric usual hours'),
    },
    'cps/asec': {
        'AGE': ([], 'years', 'age 1 or older'),
        'MIGRATE1': (['QMIGRAT1'], 'migration status', 'interstate mover (5)'),
        'MIGSTA1': (['QMIGST1B', 'QMIGRAT1G'], 'state code', 'prior state, March 1'),
        'STATEFIP': ([], 'state FIPS', 'current state, distinct from prior state'),
        'WHYMOVE': (['QWHYMOVE'], 'primary move reason', 'eligible mover with known reason'),
    },
}
# A missing topcode entry means no separate Stage 12 topcode rule applies to that field.
PERIODS = {'EARNWEEK2': 'usual week at current job', 'HOURWAGE2': 'current job',
           'UHRSWORK1': 'usual week at current main job', 'INCWAGE_CPIU_2010': 'past 12 months',
           'WKSWORK2': 'past 12 months', 'UHRSWORK': 'usual week in past 12 months',
           'MIGSTA1': 'March 1 of prior year', 'MIGRATE1': 'since March 1 of prior year',
           'WHYMOVE': 'since March 1 of prior year'}
TOPCODES = {
    'EARNWEEK2': 'released monthly topcode',
    'HOURWAGE2': 'minimum of full-delivery monthly non-NIU maxima',
    'INCWAGE_CPIU_2010': 'released state-specific income edit',
    'UHRSWORK': '99 (Topcode)',
    'UHRSWORK1': worker_profile_references.REGISTRY['uhrswork1'].rules['maximum_hours_band'],
}

SENTINELS = {
    'acs/core': {
        'EDUCD': {0: 'ambiguous', 1: 'not_applicable', 999: 'unavailable'},
        'SEX': {9: 'unavailable'}, 'AGE': {999: 'unavailable'},
        'DEGFIELD': {0: 'not_applicable'}, 'DEGFIELD2': {0: 'not_applicable'},
        'INCWAGE_CPIU_2010': {999998: 'unavailable', 999999: 'not_applicable'},
        'UHRSWORK': {0: 'not_applicable'}, 'WKSWORK2': {0: 'not_applicable'},
    },
    'cps/monthly': {
        'EDUC': {0: 'ambiguous', 1: 'not_applicable_or_missing', 999: 'unavailable'},
        'SEX': {9: 'not_applicable'},
        'EARNWEEK2': {99999999: 'not_applicable'}, 'HOURWAGE2': {99999: 'not_applicable'},
        'UHRSWORK1': {997: 'hours_vary', 999: 'not_applicable_or_missing'},
    },
    'cps/asec': {
        'MIGRATE1': {0: 'not_applicable', 9: 'unavailable'},
        'MIGSTA1': {0: 'not_applicable', 91: 'abroad', 99: 'same_house'},
        'STATEFIP': {99: 'unavailable'}, 'WHYMOVE': {0: 'not_applicable'},
    },
}
# Positive documentary statements. Monetary sentinels in the response registry use cents.
NOTES = {
    'QDEGFIELD': ('Data quality flag for DEGFIELD and DEGFIELD2.',),
    'INCWAGE': ('CodesINCWAGE is a 7-digit numeric code reporting',
                '999999 = N/A\n999998 = Missing',
                'ACS (2003-onward) top code: 99.5th percentile in state'),
    'EARNWEEK2': ('Codes999999.99 = N.I.U.', 'before deductions, rounded to preserve privacy.',
                  'The maximum value of EARNWEEK2 is calculated each month using the weighted '
                  'average of the reported earnings of the top 3% of earners.'),
    'HOURWAGE2': ('Codes999.99 = N.I.U. (Not in Universe).',
                  'the topcode in each month is the maximum value of the variable '
                  'excluding NIU records.'),
}

# The full delivered domains are verified above before any code is interpreted.
# Each group names its status and the integer forms of the documented codes with that meaning.
FLAG_CODES = {
    'acs/core': {
        'QAGE': {'nonallocation': (0,), 'edited': (1, 8), 'unavailable': (2, 3, 5, 6, 7),
                 'allocated': (4,)},
        'QEDUC': {'nonallocation': (0,), 'edited': (1, 2, 3, 4, 6, 8), 'allocated': (5,),
                  'unavailable': (7,)},
        'QDEGFIELD': {'nonallocation': (0,), 'allocated': (4,)},
        'QUHRSWOR': {'nonallocation': (0,), 'allocated': (3, 4, 5, 9)},
        'QWKSWORK2': {'nonallocation': (0,), 'edited': (1, 8), 'unavailable': (2, 3, 6, 7),
                      'allocated': (4, 5)},
    },
    'cps/monthly': {
        'QAGE': {'nonallocation': (0,), 'edited': (1, 2), 'allocated': (3, 4, 5, 6, 7),
                 'longitudinal': (8, 9, 10)},
        'QSEX': {'nonallocation': (0,), 'edited': (1, 2, 4, 5), 'allocated': (3, 6, 7, 8, 12),
                 'longitudinal': (9, 10, 11)},
        'QEDUC': {'nonallocation': (0,), 'edited': (2, 9, 10), 'allocated': (1, 3, 4, 5),
                  'longitudinal': (6, 7, 8)},
        'QEARNWEE': {'nonallocation': (0,), 'allocated': (4,)},
        'QHOURWAG': {'nonallocation': (0,), 'edited': (1, 2, 3), 'allocated': (4,)},
        'QPAIDHOU': {'nonallocation': (-1, 0), 'unavailable': (1, 2, 3), 'allocated': (4,),
                     'edited': (10, 11, 12, 13, 50, 52, 53)},
        'QUHRSWORK1': {'nonallocation': (0,), 'edited': (11, 12, 13),
                       'longitudinal': (21, 22, 23), 'allocated': (4, 41, 42, 43)},
    },
    'cps/asec': {
        'QMIGRAT1': {'nonallocation': (0,), 'allocated': (1, 2, 3, 4)},
        'QMIGST1B': {'nonallocation': (0,), 'allocated': tuple(range(1, 10))},
        'QMIGRAT1G': {'nonallocation': (0,), 'allocated': (1,), 'substate_only': (2, 3, 4, 5)},
        'QWHYMOVE': {'nonallocation': (0,), 'allocated': (1, 2, 3)},
    },
}


def _flag_map(profile, name, categories):
    if profile == 'acs/core':
        previous = {'QINCWAGE': 'QEMPSTAT', 'QSEX': 'QOCC'}.get(name, name)
        if previous in acs_target_rules.FLAG_VALUES:
            return {code: status for code, (_, status) in
                    acs_target_rules.FLAG_VALUES[previous].items()}
    if profile == 'cps/monthly' and name in cps_flow_inputs.FLAG_VARIABLES:
        return {str(int(code)): cps_flow_inputs.FLAG_CLASS_BY_LABEL[label]
                for code, label in categories.items()}
    return {str(code): status for status, codes in FLAG_CODES[profile][name].items()
            for code in codes}


def _evidence(variable, expected):
    categories = {c['value']: c['label'] for c in variable['categories']}
    payload = [variable['label'], variable['implied_decimals'], categories]
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    name = variable['name']
    if digest != expected or len(categories) != len(variable['categories']):
        raise ValueError('contrary DDI category, label or exponent: ' + name)
    notes = NOTES.get(name, ())
    if any(not any(text in note for note in variable['instructions']) for text in notes):
        raise ValueError('contrary DDI instructions: ' + name)
    return {'label': variable['label'], 'implied_decimals': variable['implied_decimals'],
            'categories': categories, 'instructions': list(notes),
            'locator': f'dataDscr/var[@name="{name}"]'}


def feature_rules(delivery: str, ddi: dict) -> dict:
    '''Return JSON-stable released domains and classifications for this delivery alone.'''
    variables = {v['name']: v for v in ddi['variables']}
    if delivery not in DOMAIN_DIGESTS or len(variables) != len(ddi['variables']):
        raise ValueError('unknown profile or duplicate DDI variable')
    fields, flags, evidence = {}, {}, {}
    for name, digest in DOMAIN_DIGESTS[delivery].items():
        if name not in variables:
            if not name.startswith('Q'):
                raise ValueError('missing DDI feature or universe field: ' + name)
            flags[name] = {'availability': 'unavailable', 'statuses': {},
                           'locator': f'dataDscr/var[@name="{name}"] (absent)'}
            continue
        item = _evidence(variables[name], digest)
        evidence[name] = item
        if name.startswith('Q'):
            statuses = _flag_map(delivery, name, item['categories'])
            if set(statuses) != {str(int(code)) for code in item['categories']}:
                raise ValueError('incomplete DDI flag classification: ' + name)
            flags[name] = {**item, 'availability': 'documented', 'statuses': statuses}
    for name, (required, unit, applies) in FEATURES[delivery].items():
        cents = name in ('HOURWAGE2', 'EARNWEEK2')
        value_field = name + '_cents' if cents else name
        fields[name] = {**evidence[name], 'field': name, 'feature_id': delivery + '/' + name,
                        'value_field': value_field,
                        'applicability_field': ('INCWAGE' if name == 'INCWAGE_CPIU_2010'
                                                else value_field),
                        'period': PERIODS.get(name, 'at interview'), 'topcode': TOPCODES.get(name),
                        'applicability': applies, 'flags': list(required), 'units': unit,
                        'sentinels': {str(k): v for k, v in
                                      SENTINELS[delivery].get(name, {}).items()}}
    if delivery == 'cps/monthly':
        # The sparse DDI lists special codes; the selected public hours reference documents 99+.
        fields['UHRSWORK1']['valid_range'] = [0, 99]
    if delivery == 'acs/core':
        fields['INCWAGE_CPIU_2010']['applicability_range'] = [0, 9_999_999]
    registry = {'version': VERSION, 'delivery': delivery, 'fields': fields, 'flags': flags,
                'evidence': evidence, 'unavailable_features': (
                    ['DEGFIELD', 'DEGFIELD2', 'WKSWORK2'] if delivery == 'cps/monthly' else [])}
    if delivery == 'cps/asec':
        if 'QSTATEFIP' in variables:
            raise ValueError('current household state evidence differs from selected delivery')
        flags['QSTATEFIP'] = {'availability': 'unavailable', 'statuses': {},
                              'locator': 'dataDscr/var[@name="QSTATEFIP"] (absent)'}
        # MIGSTA1 enumerates the individual states and DC; STATEFIP additionally enumerates
        # historical multistate combinations. The estimator also checks its pinned state frame.
        aggregates = fields['STATEFIP']['categories'].keys() - fields['MIGSTA1']['categories']
        fields['STATEFIP']['sentinels'].update({str(int(code)): 'nonstate' for code in aggregates})
        registry['migration'] = {'interstate': 5, 'minimum_age': 1, 'job_reasons': [4, 5, 6, 8],
                                 'strict_flags': ['QMIGRAT1', 'QMIGST1B', 'QMIGRAT1G'],
                                 'strict_job_flag': 'QWHYMOVE',
                                 'strict_geo_statuses': ['nonallocation', 'substate_only'],
                                 'endpoints': 'distinct states in selected 50-state and DC frame'}
    return registry


def flag_status(rules: dict, flag: str, value: int | str | None, *, applicable=True) -> str:
    '''Require a documented flag code even on rows outside the substantive universe.'''
    if value is None:
        status = 'unavailable'
    else:
        domain = rules['flags'][flag]
        code = str(value)
        if code not in domain['statuses'] and code not in domain.get('categories', {}):
            raise ValueError('unknown nonmissing flag value: ' + flag)
        status = domain['statuses'][str(int(code))]
    return status if applicable else 'not_applicable'


def value_status(rules: dict, field: str, value: int | None) -> str:
    '''Classify applicability using the raw INCWAGE or integer cents for pay fields.'''
    if value is None:
        return 'unavailable'
    item = rules['fields'][field]
    if 'applicability_range' in item:
        lower, upper = item['applicability_range']
        if not lower <= value <= upper:
            return 'unavailable'
    if str(value) in item['sentinels']:
        return item['sentinels'][str(value)]
    if 'valid_range' in item:
        lower, upper = item['valid_range']
        return 'valid' if lower <= value <= upper else 'unavailable'
    if item['categories'] and value not in {int(code) for code in item['categories']}:
        return 'unavailable'
    return 'valid'
