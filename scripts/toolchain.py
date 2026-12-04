"""Read the upstream Windows CI contract without relying on YAML formatting."""
import re


def windows_toolchain(text):
    import yaml
    # BaseLoader retains scalar spelling (e.g. 3.10, not float 3.1) and
    # never constructs Python objects from upstream YAML.
    class UniqueLoader(yaml.BaseLoader):
        pass

    def mapping(loader, node):
        result = {}
        for key_node, value_node in node.value:
            key = loader.construct_object(key_node)
            if not isinstance(key, str) or key in result:
                raise ValueError('Unsupported or duplicate workflow key: '+str(key))
            result[key] = loader.construct_object(value_node)
        return result

    UniqueLoader.add_constructor('tag:yaml.org,2002:map', mapping)
    try:
        doc = yaml.load(text, Loader=UniqueLoader)
    except yaml.YAMLError as exc:
        raise ValueError('Invalid upstream workflow YAML') from exc
    jobs = doc.get('jobs', {}) if isinstance(doc, dict) else {}
    job = jobs.get('build_windows_amd64') if isinstance(jobs, dict) else None
    if not isinstance(job, dict) or not isinstance(job.get('steps'), list):
        raise ValueError('Windows AMD64 job contract changed')
    if not re.fullmatch(r'windows-(?:latest|\d+)', str(job.get('runs-on'))):
        raise ValueError('Windows runner contract changed')
    steps = job['steps']
    if not all(isinstance(step, dict) for step in steps):
        raise ValueError('Invalid Windows job step')

    def action(name):
        matches = [s for s in steps if isinstance(s.get('uses'), str)
                   and s['uses'].split('@', 1)[0].lower() == name.lower()]
        if len(matches) != 1 or '@' not in matches[0]['uses']:
            raise ValueError('Missing or ambiguous Windows toolchain action: '+name)
        return matches[0]

    def version(name, key):
        inputs = action(name).get('with', {})
        value = inputs.get(key) if isinstance(inputs, dict) else None
        if not isinstance(value, str) or not re.fullmatch(r'\d+(?:\.\d+){0,2}(?:\.x)?', value):
            raise ValueError('Unsupported version declaration: '+name+'/'+key+' = '+repr(value))
        return value

    node = version('actions/setup-node', 'node-version')
    pnpm = version('pnpm/action-setup', 'version')
    python = version('actions/setup-python', 'python-version')
    uv = action('astral-sh/setup-uv')['uses'].split('@', 1)[1]
    if not re.fullmatch(r'v\d+\.\d+\.\d+|[0-9a-f]{40}', uv):
        raise ValueError('Unsupported uv action reference: '+uv)
    go_inputs = action('actions/setup-go').get('with', {})
    if not isinstance(go_inputs, dict) or go_inputs.get('go-version-file') != 'wox.core/go.mod':
        raise ValueError('Go toolchain declaration changed')
    recipes = [s.get('run', '') for s in steps if isinstance(s.get('run'), str)]
    if not any(re.search(r'\bmake\s+build\b', r) and 'WINDOW_HOOK_REQUIRE_32=1' in r for r in recipes):
        raise ValueError('Windows build recipe changed')
    return {'node':node, 'pnpm':pnpm, 'python':python, 'uv_action':uv.removeprefix('v')}
