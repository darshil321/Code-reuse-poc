"""Curated known answers. Each row was read by hand against the real commit: F was written by hand, the commit removed it and called G, and G already existed at the index commit."""
import json, subprocess, re, hashlib, pickle
import extract as X
G=[ # id, repo, sha, F, F_file regex, [(G name, path regex)], area
("af1","airflow","2240e913","get_secret","example_ads",[("get_secret","google/common/utils/get_secret.py")],"backend"),
("bs1","backstage","18e78829","resolveFeature","loader.ts",[("resolveAsyncFeatures","frontend-defaults/src/resolution.ts")],"frontend"),
("gr1","grafana","3ee72e15","stubFFEnabled","setDashboardPanelContext.test",[("setTestFlags","grafana-test-utils")],"test"),
("gr2","grafana","3b458b15","AnnotationTooltipHeaderCloseIcon","CloseIcon",[("CloseButton","CloseButton.tsx")],"ui"),
("gr3","grafana","79abb094","useRatioResize","hooks.ts",[("useSnappingSplitter","useSnappingSplitter.ts")],"ui"),
("gr4","grafana","9d88b769","notebookWriteError","notebookResource",[("extractErrorMessage","public/app/api/utils.ts")],"util"),
("gr5","grafana","4fe7eda8","useCanViewContactPoints","useAbilities",[("useGlobalContactPointAbility","useContactPointAbility")],"frontend"),
("gr6","grafana","ced85600","GrafanaRouteLoading","GrafanaRouteLoading",[("PageLoader","components/PageLoader/PageLoader.tsx")],"ui"),
("gr7","grafana","a32d44c5","matcherToObjectMatcher","alertmanager.ts",[("matcherToObjectMatcher","unified/utils/matchers.ts")],"util"),
("gr8","grafana","3090095e","isRecord","queryCoauthoringContracts",[("isRecord","core/utils/isRecord.ts")],"util"),
("gr9","grafana","7508107c","getPanelPosition","dashboards-move-panel",[("getPanelPosition","dashboard-new-layouts/utils.ts")],"test"),
("gr10","grafana","7508107c","movePanel","dashboards-move-panel",[("movePanel","dashboard-new-layouts/utils.ts")],"test"),
("gr11","grafana","1f8863d8","Portal","Typeahead.tsx",[("Portal","components/Portal/Portal.tsx")],"ui"),
("kb1","kibana","5c833116","toError","canvas_state_machine",[("getFormattedError","streams_app/public/util/errors.ts")],"util"),
("kb2","kibana","1bab9985","BIND_CHANNEL_ROUTE","use_relay_app_bindings",[("buildPath","core/packages/http/browser/src/utils.ts")],"util"),
("kb3","kibana","1520e39c","ensureCreateEndpointBlocklistsList","blocklists/index",[("ensureArtifactListExists","endpoint_artifact_services")],"backend"),
("kb4","kibana","5a15a16d","createActionsRegistryMock","",[("createSetupMock","plugins/shared/actions/server/mocks.ts")],"test"),
("kb5","kibana","d9d4036a","createFakeLogger","create_fake_logger",[("createLoggerMock","kbn-logging-mocks/src/logger.mock.ts"),("createLoggingSystemMock","core/packages/logging/server-mocks/src/logging_system.mock.ts")],"test"),
("kb6","kibana","c8ba7857","findStepRecursive","extract_workflow_metadata",[("getStepByNameFromNestedSteps","definition_utils.ts")],"util"),
("kb7","kibana","7d9f65b8","selectCommonlyUsedDateRange","alerts_table",[("setCommonlyUsedTime","kbn-scout/src/playwright/page_objects/date_picker.ts")],"test"),
("kb8","kibana","b416acc3","displayCount","label_node_badges",[("getAbbreviatedNumber","get_abbreviated_number.ts")],"util"),
("kb9","kibana","151b4ccd","isColumnOfType","context_variables",[("isColumnOfType","kbn-lens-common/datasources/form_based/helpers.ts"),("isColumnOfType","operations/definitions/helpers.tsx")],"util"),
("kb10","kibana","c7d3f681","validate","inlinestats/validate",[("validate","registry/stats/validate.ts")],"backend"),
("kb11","kibana","cec0f586","mergeAttachmentRefs","add_round_complete_event",[("mergeAttachmentRefs","migrate_attachments.ts")],"backend"),
("kb12","kibana","9631de53","useCancellableSearch","aiops",[("useCancellableSearch","ml/cancellable_search/src/use_cancellable_search.ts")],"frontend"),
("kb13","kibana","6d804880","toEmbeddableTab","to_search_embeddable_by_value_state",[("fromStoredSearchEmbeddableByValue","discover/common/embeddable/transform_utils.ts")],"backend"),
("kb14","kibana","ff1db0b6","withTimeout","kbn-ftr-llm-proxy",[("withTimeout","kbn-std/src/promise.ts")],"util"),
("kb15","kibana","ff1db0b6","*race","kbn-check-saved-objects-cli/src/util/servers",[("withTimeout","kbn-std/src/promise.ts")],"util"),
("kb16","kibana","ff1db0b6","*race","kbn-scout/src/playwright/utils/axe",[("withTimeout","kbn-std/src/promise.ts")],"util"),
("kb17","kibana","59e4e016","getYamlData","",[("readRolesDescriptorsFromResource","kbn-es/src/utils/read_roles_from_resource.ts")],"backend"),
("kb18","kibana","abb45096","alertsIndex","entities_with_alerts_query",[("getAlertsIndex","security_solution/common/entity_analytics/utils.ts")],"util"),
("k81","kubernetes","0e316aaa","getContainerSpec","kuberuntime_container_linux",[("GetContainerSpec","pkg/kubelet/container/helpers.go")],"backend"),
("k82","kubernetes","0fa7375f","isRestartableInitContainer","validation.go",[("IsRestartableInitContainer","pkg/api/pod/util.go")],"util"),
("k83","kubernetes","a69f033c","getRestartableInitContainers","prober_manager",[("ContainerIter","pkg/api/v1/pod/util.go")],"backend"),
("k84","kubernetes","31d1147f","parseCPUList","numa_linux",[("Parse","k8s.io/utils/cpuset/cpuset.go")],"util"),
("se1","sentry","1a619fb9","QuestionTooltip","questionTooltip",[("InfoTip","core/info/infoTip.tsx")],"ui"),
("se2","sentry","ba9cd4ed","traceReducerExhaustiveActionCheck","traceState",[("unreachable","utils/unreachable.tsx")],"util"),
("se3","sentry","634df5f2","_infer_team_id_from_channel_data","parsing.py",[("get_path","src/sentry/utils/safe.py")],"backend"),
("se4","sentry","634df5f2","_infer_integration_id_from_card_action","parsing.py",[("get_path","src/sentry/utils/safe.py")],"backend"),
("se5","sentry","8ea8745a","formatNotebookDate","investigations",[("DateTime","components/dateTime.tsx")],"ui"),
("se6","sentry","acc327c6","queryList","metricSelectRow",[("decodeList","utils/queryString.tsx")],"util"),
("se7","sentry","c5231f15","ErrorsCell","conversationsTable",[("ErrorCell","pages/agents/utils/cells.tsx")],"ui"),
("se8","sentry","60b3ffd6","PlainTagList","tags.tsx",[("AttributesTree","traceItemAttributes/attributesTree.tsx")],"ui"),
("se9","sentry","d57f72b0","ConnectorRow","connectorRow",[("IntegrationRow","integrationRow.tsx")],"ui"),
("se10","sentry","4535a6fb","get_detector_validator","organization_detector_details",[("get_detector_validator","organization_detector_index.py")],"backend"),
("se11","sentry","574fe5a1","ChartLegend","droppedDataChart",[("ChartLegend","charts/chartLegend.tsx")],"ui"),
("se12","sentry","7f8f6cfd","useVirtualizedItems","listBox/index",[("useVirtualizedItems","compactSelect/useVirtualizedItems.tsx")],"ui"),
("se13","sentry","7bfcefb8","SaveConversationQueryModal","saveConversationQueryButton",[("openSaveQueryModal","actionCreators/modal.tsx")],"ui"),
("se14","sentry","3e0fa48b","styleKind","",[("getStyledCallInfo","ast/utils/styled.ts")],"util"),
("se15","sentry","beaccb5","FeatureFeedback","eatureFeedback",[("FeedbackButton","feedbackButton/feedbackButton.tsx")],"ui"),
]
def git(r,*a): return subprocess.run(["git","-C","/home/claude/repos/"+r,*a],capture_output=True).stdout
def ident(n,lines,src):  # innermost fn/arrow block text when F is nested or anonymous
    return None
if __name__=="__main__":
    out=[]; S={}
    for id,r,sha,F,ff,gs,area in G:
        sha=git(r,"rev-parse",sha).decode().strip(); par=sha+"^"
        fs=[l for l in git(r,"diff-tree","-r","--no-commit-id","--name-only",sha).decode().splitlines() if X.lang_of(l) and re.search(ff,l)]
        hit=None
        for f in fs:
            b=git(r,"show",f"{par}:{f}")
            if not b: continue
            t=b.decode("utf8","replace")
            if F=="*race":
                for s in X.extract(f,b)["syms"]:
                    body=b[s["b0"]:s["b1"]].decode()
                    if "Promise.race" in body and s["kind"]!="class": hit=(f,s["name"],s["line"],s["end"],body)
            else:
                for s in X.extract(f,b)["syms"]:
                    if s["name"]==F: hit=(f,F,s["line"],s["end"],b[s["b0"]:s["b1"]].decode("utf8","replace")); break
                if not hit:
                    m=re.search(r"(?m)^([ \t]*)(?:export )?(?:async )?(?:function|const) "+re.escape(F)+r"\b.*$",t)
                    if m:
                        ls=t[m.start():].splitlines(); ind=m.group(1); n=1
                        while n<len(ls) and not (ls[n].startswith(ind) and ls[n][len(ind):len(ind)+1] in "})" and ls[n].strip()[:1] in "})"): n+=1
                        body="\n".join(ls[:n+1]) if "{" in ls[0] or "(" in ls[0] and not ls[0].rstrip().endswith(";") else ls[0]
                        l0=t[:m.start()].count("\n")+1; hit=(f,F,l0,l0+n,body)
            if hit: break
        out.append(dict(id=id,repo=r,sha=sha,date=git(r,"log","-1","--format=%cs",sha).decode().strip(),subject=git(r,"log","-1","--format=%s",sha).decode().strip(),
            F=hit and hit[1],F_file=hit and hit[0],F_line=hit and hit[2],F_end=hit and hit[3],F_src=hit and hit[4],answers=[dict(name=n,path=p) for n,p in gs],area=area))
    json.dump(out,open("gold.json","w"),indent=1)
    for o in out:
        if o["repo"] not in S: S={o["repo"]:pickle.load(open(f"scan_{o['repo']}.pkl","rb"))}
        s=S[o["repo"]]; fnd=[]
        for a in o["answers"]:
            a["found"]=[f"{f['path']}:{y['line']}" for f in s["files"] if re.search(re.escape(a["path"]) if False else a["path"],f["path"]) for y in f["syms"] if y["name"]==a["name"]]
            fnd+=a["found"]
        ex=git(o["repo"],"cat-file","-t",f"{s['base']}:{o['F_file']}").decode().strip()=="blob" if o["F_file"] else None
        print(o["id"],o["F"],o["F_file"] and o["F_file"][-45:],"L",o["F_src"] and o["F_src"].count("\n")+1,"| F file at index commit:",ex,"| answer in index:",[x[-70:] for x in fnd])
    json.dump(out,open("gold.json","w"),indent=1)
