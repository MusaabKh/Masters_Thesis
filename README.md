# What-if studies on web-based simulators

The software developed as part of this thesis consists of a framework for conducting what-if studies on web-based simulators and a user interface implemented using Streamlit. Through this interface, we can access the four simulators listed in the following table.

| Page | Simulator | Requirements |
|---|---|---|
| Traffic Simulation | [traffic-simulation.de](https://traffic-simulation.de) (microscopic traffic flow) | Internet access |
| NetLogo Cooperation | [NetLogo Web](https://www.netlogoweb.org), Cooperation model (agent-based) | Internet access |
| En ROADS | [En-ROADS](https://en-roads.climateinteractive.org) (climate policy, system dynamics) | Internet access |
| Madaster | [Madaster](https://platform.madaster.com) (building life-cycle assessment) | A Madaster account and an onboarded building (see Section 4) |

For each simulation run, we follow the same execution procedure: validation, reset, application of inputs, verification of the applied inputs, preparation, execution and extraction of outputs. To allow users to trace and reproduce the results, we perform checks during execution and record the inputs, outputs and execution conditions of each run. An optional component (the insights engine, see Section 5) makes use of a local language model to explain the results in natural language.

## 1. Installation (one-time setup)

The software was developed on Windows 11 using Python 3.12. Following a fresh installation using Python 3.14, the tests and a live simulation run were also completed successfully. A Python version of 3.11 or higher is required. To install the software and its dependencies, execute the following commands in PowerShell from the project directory.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m playwright install chromium
```

- The three browser-based simulators make use of the Chromium browser provided by Playwright, which is installed using the last command.
- The versions of the dependencies used during testing, including pytest, are specified in `requirements.txt` and should be retained. Since installing a newer version of Playwright also installs a newer version of Chromium, deviations from these versions may affect browser execution. On one of the machines used for testing, the newer Chromium version could only be started in headless mode. Disabling the **Headless browser** option resulted in the error "spawn UNKNOWN".
- If the execution of `Activate.ps1` is restricted by PowerShell, it can be enabled for the current PowerShell session using `Set-ExecutionPolicy -Scope Process Bypass`. Alternatively, `.\.venv\Scripts\python.exe` can be invoked directly.
- Since the Madaster page makes use of the locally installed **Google Chrome** browser, Chrome needs to be installed when conducting studies using Madaster.
- On Linux and macOS, the virtual environment is activated using `source .venv/bin/activate` instead of the second command. The software has not been tested on these operating systems.

## 2. Starting the application

Once the required dependencies have been installed, the user interface can be started using the following commands.

```powershell
.\.venv\Scripts\Activate.ps1
python -m streamlit run ui/Madaster.py
```

The user interface can then be accessed at http://localhost:8501. Each of the four simulators can be selected through its respective page in the sidebar.

The procedure for using the individual simulator pages is as follows:

1. Click on **Start** in the sidebar to establish the simulator session in a separate browser. For the three browser-based simulators, disable the **Headless browser** option before starting the session if the interaction with the simulator is to be observed. In this case, the browser window should remain visible, since obscuring the window results in the browser slowing down its execution.
2. Depending on the type of study to be conducted, select the corresponding tab:
   - **Live**: Specify the inputs and click on **Run** to execute the simulation. The corresponding outputs are displayed below the inputs. The result can be saved as a scenario using **Save as scenario**.
   - **Compare**: Compare two previously saved scenarios. Using **Run the breakdown**, the difference between the scenarios can be decomposed into the effects of the individual input changes and their combined interaction. The breakdown is saved as a study.
   - **1-D sweep** / **2-D sweep**: Specify one or two inputs and their respective values, and click on **Run sweep**. The results are presented in the form of a table and charts and are saved as a study.
   - **Studies**: Access previously saved studies along with their tables and charts. Individual rows can also be saved as scenarios.
3. For traffic-simulation.de and NetLogo Web, the sidebar additionally allows users to specify the warm-up period, run length, number of repetitions and random seeds. Since these simulators are stochastic, fixed seeds are used to facilitate the reproducibility of their results.
4. Once the studies have been completed, click on **Stop** to terminate the simulator session. The results remain available in the `runs/` directory.

The **Developer: evaluation mode** section in the sidebar provides the functionality to disable the execution checks. This option was introduced specifically for Experiment E2, in which the importance of these checks was examined, and should remain disabled when conducting studies under normal execution conditions.

## 3. Madaster

Unlike the other simulators, Madaster performs its computations on its own platform, and the execution of a simulation run involves modifications to a building stored on the platform. Hence, modifications made through the application are restricted to a **sandbox** (a design variant of the building) rather than the validated original.

- **Login:** After clicking on **Start**, a Chrome window opens the Madaster platform, through which the user can log into their account if required. The login session is retained in `.ui_browser_profile/` for subsequent sessions. The user's password is not handled by the application.
- **Buildings:** The buildings integrated into the framework, including their sandbox identifiers and the identifiers of the protected originals, are specified in `data/madaster/buildings.yaml`. The two buildings currently listed (`S0_sandbox`, `S1_holz_variante`) belong to the author's account. Users accessing Madaster through another account first need to onboard a building of their own (see Section 4). The building to be used as the baseline is selected through **Building (baseline)** in the sidebar before clicking on **Start**.
- **Sandbox safety:** Each modification to the sandbox is recorded in `runs/madaster/journal.jsonl` prior to its application. While the sandbox is restored upon completion of a parameter sweep, restoration following individual runs in the **Live** tab is initiated using **Restore baseline**. The **Verify baseline (full diff)** option allows users to compare every element of the sandbox with the corresponding element in the recorded snapshot. Since the change log is required for restoring the sandbox following a crash, it must not be modified or deleted manually.

## 4. Onboarding a building (Madaster)

To conduct studies on an additional building using Madaster, the building first needs to be integrated into the framework as a baseline. This involves recording a snapshot of the sandbox, retrieving its reference results and defining the inputs (referred to as levers) available for the building. Steps 2 and 3 involve only read operations on Madaster.

1. **Creating the sandbox in Madaster.** Open the validated building and navigate to General → Design to create a design variant named "<name> - sandbox". Once Madaster has completed the calculation of the design variant, obtain the object identifiers (the GUIDs in the respective web addresses) of both the **sandbox** variant and the **validated original**.
2. **Recording the sandbox snapshot.** With `src` included in the Python path, execute the following commands:

   ```powershell
   $env:PYTHONPATH = "src"
   python -m sim_framework.adapters.madaster.onboard --sandbox <sandbox id> --protect <original id> --name S0_<name> --description "<text>"
   ```

   - A Chrome window opens, through which the user logs into Madaster. The script waits for the login to be completed for up to 15 minutes.
   - The script does not allow a protected building to be onboarded. Furthermore, if the calculation of the sandbox has not been completed, the onboarding procedure is interrupted. In this case, recalculate the sandbox in Madaster or specify `--recalculate`. The `--dry-run` option allows the data to be retrieved and reported without performing write operations.
   - The script generates `data/madaster/baselines/S0_<name>.snapshot.json.gz`, containing the data of all elements and their respective layers, and `S0_<name>.manifest.json`, containing the reference results (e.g. GWP per module, MCI and NPV) and the fingerprint of the snapshot. The building is also registered in `data/madaster/buildings.yaml`. The first building registered is selected as the default.
3. **Generating the inputs.** Following the onboarding procedure, the inputs for the building are generated using the following command:

   ```powershell
   python -m sim_framework.adapters.madaster.generate S0_<name>
   ```

   - The script groups the building elements according to their respective products, selects the relevant groups and applies the templates specified in `data/madaster/lever_templates.yaml`. To provide inputs for product substitutions, the Madaster catalogue is searched for alternative products. Log into Madaster if required. By specifying `--no-search`, both the catalogue search and the generation of inputs for product substitutions are omitted.
   - The generated files include `S0_<name>.levers.yaml`, which defines the modifications associated with each input, and `S0_<name>.schema.yaml`, which describes the inputs presented in the user interface and their respective properties (type, unit, bounds and default value).
4. **Reviewing and adjusting the inputs.** The generated files can be modified to disable individual levers or restrict their ranges and available choices. To retain such modifications when the inputs are regenerated, specify them in `S0_<name>.levers.custom.yaml` and execute `generate` again. An example of these modifications is provided below:

   ```yaml
   include:                       # groups the ranking left out
     - {template: lifespan, product: "Glued laminated timber (Glulam)"}
   levers:
     swap__gravel:
       drop_choices: [cellular glass]      # remove a product choice (matched by key or a word of its name)
     swap__cross_laminated_timber_clt:
       keep_choices: [Glued laminated timber]
     life__gravel: {enabled: false}        # switch a lever off
   ```

5. **Verifying the baseline through the user interface.** Once the inputs have been generated, start the application, select `S0_<name>` through **Building (baseline)** and click on **Start**. Using **Verify baseline (full diff)**, verify that the state of the sandbox agrees with the recorded snapshot. The results obtained by clicking on **Run** in the **Live** tab without modifying any inputs should agree with the reference results recorded in the manifest, except for potential variations due to changes on the platform (see Section 10).

Each lever defines one of the following generic actions to be applied to a group of elements: `relink` (substitute the product), `edit` (modify an individual field, e.g. service life or reuse share), `edit_pattern` (modify several fields, e.g. those associated with a detachability class), `scale` (scale the quantity of an element) or `exclude` (exclude elements from the assessment).

## 5. Enabling the insights engine (optional)

To assist users in interpreting the results of a study, we provide an optional insights engine which makes use of a **local** language model. For an individual scenario, the information passed to the model consists of the recorded inputs, their descriptions and the corresponding outputs. In the case of a comparison, we also provide the model with the saved breakdown. The explanation generated by the model is displayed in the user interface. Since the model is executed locally, the data do not leave the computer. It should be noted that the insights engine is not required to use the remaining components of the application.

### 5.1 Starting a model server

**LM Studio** (OpenAI-compatible, used for Experiment E8 of the thesis):

1. Install [LM Studio](https://lmstudio.ai) and download a language model, e.g. `qwen3-4b-instruct-2507`. The model requires approximately 2.5 GB of storage, generates answers directly and can be executed on a GPU with 8 GB of memory.
2. Start the model server and load the model through LM Studio or by executing the following commands using its command-line tool:

   ```powershell
   & "$env:USERPROFILE\.lmstudio\bin\lms.exe" server start
   & "$env:USERPROFILE\.lmstudio\bin\lms.exe" load qwen3-4b-instruct-2507 --context-length 8192 -y
   ```

   The downloaded models and their respective identifiers can be retrieved using `lms ls`, while `lms ps` lists the loaded models. The server can be accessed at `http://127.0.0.1:1234/v1`.

**Ollama** (alternative): Install [Ollama](https://ollama.com) and retrieve the model using `ollama pull qwen2.5:3b`. The server can be accessed at `http://localhost:11434`.

### 5.2 Configuring the application

After starting the model server, we need to specify how the application communicates with the server and which model is to be used. For this purpose, open **LLM insights** in the sidebar of the selected simulator page and configure the settings listed below.

| Setting | Value |
|---|---|
| Enabled | Enable this option to use the insights engine. Disable it to prevent requests to the model server. |
| Backend | `openai` for LM Studio, vLLM or llama-server; `ollama` for Ollama |
| Base URL | `http://127.0.0.1:1234/v1` (LM Studio) or `http://localhost:11434` (Ollama) |
| Model | Model identifier provided by the server, e.g. `qwen3-4b-instruct-2507`. The default is `qwen/qwen3.5-9b`. |
| Max tokens | The default is 6000. While reasoning models require a larger number of tokens, models that generate answers directly require fewer tokens. |
| Temperature | The default is 0.3. A temperature of 0 provides the most reproducible answers. |
| Request timeout | The default is 900 s. A longer timeout may be required when executing large reasoning models on a GPU with limited resources. |
| Prompts | `scenario_interpret_v2` (individual result) and `scenario_compare_v3` (scenario comparison), provided in `data/insights/prompts/`. |

These settings are maintained for the session of the selected page. Hence, when we navigate to another simulator page or reload the application, we need to specify the settings again. Before submitting a request, the application checks whether the server can be reached and whether the selected model is loaded. If either of these requirements is not met, a message is displayed in the user interface.

### 5.3 Generating explanations

Depending on whether we want to interpret the results of an individual scenario or compare two scenarios, we can initiate the explanation as follows:

- **Live tab:** Once a run has been executed using **Run**, click on **Interpret this scenario** below the outputs.
- **Compare tab:** Select two saved scenarios and click on **Interpret this comparison**. If we have previously conducted a breakdown for the two scenarios using **Run the breakdown**, the individual effects and their combined interaction are also passed to the language model, along with the confidence intervals for repeated runs. The study used for this purpose is identified in the caption. If no such study is available, the model is instructed to indicate that the contributions of the individual changes are not known.

In addition to the explanation, we display the model used, the prompt, the time taken to generate the explanation and the number of tokens. To examine the information provided to the model, users can access **Full prompt sent**. The explanation is retained for the duration of the page session, and a new explanation can be generated by clicking on the same button again.

As discussed in Experiment E8, while the smaller models were able to reproduce numerical values, they frequently misinterpreted the interactions between inputs and the variability of the results. Hence, users should refer to the tables and charts of the study when examining the results and consider the explanations as preliminary interpretations.

Apart from generating explanations through the user interface, we can also use the insights engine from the command line to interpret previously saved scenarios:

```powershell
$env:PYTHONPATH = "src"
python -m insights.cli list-prompts
python -m insights.cli compare --input <scenarios.json> --baseline <name> --alt <name> --simulator "En-ROADS" --model qwen3-4b-instruct-2507
```

## 6. Tests

To examine the functionality of the individual components of the framework, we provide 65 unit tests which can be executed using the following command:

```powershell
python -m pytest
```

These tests take approximately 5 s and do not require an internet connection or a browser. To further examine the interaction between the components of the user interface and the functionality of the Madaster adapter, we provide offline test scripts which make use of substitutes for the external components. These can also be executed without a browser using the following commands:

```powershell
$env:PYTHONIOENCODING = "utf-8"
python -B tests\offline_panel_plug_and_play.py
python -B tests\offline_panel_repeats.py
python -B tests\offline_panel_runner_tabs.py
python -B tests\offline_lazy_reset.py
python -B tests\offline_percent_fields.py
python -B tests\offline_plausibility.py
```

Each script reports the checks performed and indicates their outcome at the end of execution (`RESULT: PASS` or `n/n checks passed`). Apart from the offline tests, we provide `tests\live_warmup_convergence.py` to examine the time required for the traffic and NetLogo models to settle using their respective web pages. The results obtained from this script are stored in `runs\warmup_convergence.csv`.

## 7. Organisation of the source code

To provide an overview of the implementation, the following listing outlines the directories of the project and describes the functionality of the components contained in each directory.

```
src/sim_framework/          Simulator-independent framework
  adapter/                  Adapter contract (base.py) and input schema (schema.py)
  execution/                Execution procedure, checks, run statuses and result cache
  explorer/                 Scenario comparisons, 1-D and 2-D sweeps, breakdown (study.py)
  analysis/                 Generation of tables and charts for studies
  provenance/               Storage of run records, scenarios and studies
  validation/               Validation of input types and bounds; verification of applied inputs
  adapters/                 Simulator-specific adapters: traffic_sim_de, netlogo_web, enroads, madaster
src/insights/               Insights engine: model backends, prompts, retrieval of breakdowns, CLI
ui/                         Streamlit user interface: Madaster.py (entry page), pages/ (other simulators),
                            _whatif_panel.py (common tabs), _adapter_worker.py (execution in a
                            background thread and registration of adapters)
data/                       Input schemas and scenarios per simulator; Madaster buildings and levers;
                            prompt templates for the insights engine
runs/                       Data generated by the application (excluded from version control), per simulator:
                            provenance/ (one record per run), studies/, scenarios/, cache.jsonl
tests/                      Unit tests (pytest) and offline/live test scripts
experiments/                Evaluation experiments conducted as part of the thesis
  E2/                       Comparison of runs with and without checks: pairs.json (study pairs), analyse_e2.py
  E3/                       Verification of runs through a second channel: results and screenshots
  E4/                       Calculation of module D using platform product data: product record and result
  E5/                       Ten seeds per input configuration: studies.json, analyse_e5.py, LOG.md
  E8/                       Explanations generated by local language models: prompts, ground truth, studies
```

To reproduce the analysis of the results obtained in Experiments E2 and E5, we provide the scripts `analyse_e2.py` and `analyse_e5.py`. These scripts read the lists of studies for the respective experiments and retrieve the corresponding records from `runs/`. Following the analysis, the results are written to `results.json` and `results.md` in the directory of the respective experiment. If these files already exist, they are overwritten.

## 8. Execution of simulation runs

The execution procedure implemented in `SimulationRunner` is used for individual runs, scenario comparisons and parameter sweeps. To execute a run, the runner coordinates the operations provided by the corresponding adapter in the following sequence:

```
reset(scenario) → apply all inputs → verify the read-back → prepare → warm-up → run → read outputs → record
```

Depending on the simulator, the implementation of these operations makes use of the functionality provided by the simulator itself. If one of the steps fails, the run is terminated and assigned the corresponding status (`FAILED_SCHEMA`, `FAILED_BOUNDS`, `FAILED_RESET`, `FAILED_APPLY`, `FAILED_RUN`, `FAILED_EXTRACT`) instead of returning an erroneous result. When conducting a study, the framework then proceeds to the next run.

To account for differences between simulators, each adapter specifies the unit of time (`time_unit`: seconds, ticks or none), the default warm-up period and run length, and the capabilities of the simulator. For instance, the `deterministic` capability is used to determine whether previously computed results can be cached. For simulators with persistent state declared as `restorable`, the baseline is restored and the restored state is verified at the end of each study.

## 9. Integration of an additional simulator

To integrate a new simulator, we first need to implement the operations through which the framework interacts with the simulator. Having implemented these operations, we can define the inputs of the simulator and make its functionality available through the user interface. The steps required for the integration are as follows:

1. Implement an adapter in `src/sim_framework/adapters/<name>/` which inherits from the abstract class `SimulatorAdapter` (`adapter/base.py`). The operations to be implemented include `open`, `close`, `parameter_schema`, `scenarios`, `reset`, `apply_parameters`, `verify_applied`, `step` and `extract_outputs`. Depending on the characteristics of the simulator, we can override `prepare_measurement`, `metric_labels`, `setup_outputs`, `capabilities`, `time_unit` and the default values related to run length. The purpose of `setup_outputs` is to distinguish the outputs describing the configuration of a run from the results of the simulation. For instance, in the case of traffic-simulation.de, the number of lanes, detectors, road length and simulated time are recorded but are not displayed as simulation results in the user interface.
2. Define the inputs of the simulator in `data/<name>/schema.yaml`, specifying their type, unit, bounds, default value and tolerance.
3. Once the adapter has been implemented, register its factory in `ui/_adapter_worker.py` using `register_adapter("<name>", ...)`.
4. To make use of the adapter through the user interface, add a page in `ui/pages/` which loads the input schema and calls `whatif_panel.render(...)`. The pages of the four integrated simulators, which consist of 100–300 lines of code, can serve as a reference for implementing this page. To provide access to the insights engine, use `whatif_panel.render_llm_sidebar("<prefix>")`.

Following the integration of the simulator, we can make use of the existing components for conducting studies, performing checks, recording and caching results, providing the common tabs and generating explanations without implementing this functionality again.

## 10. Known issues

When conducting studies using the framework, the following limitations need to be taken into consideration:

- **NetLogo:** Under heavy CPU load, the simulation may advance by one tick beyond the specified target (e.g. tick 501 instead of 500). While such a run is still recorded with the status `OK`, we retain the tick reached by the model in the corresponding outputs (`ticks`).
- **Studies tab:** When a new study is saved, the study previously selected in the user interface remains selected. Hence, to examine the results of the new study, users need to select it from the dropdown menu.
- **Variations in Madaster results:** Since the data used by Madaster to recalculate the building may change over time, the results obtained for the same configuration may also differ (e.g. the end-of-life NPV). Therefore, when comparing the results of different runs, we should either conduct the runs within a short period of time or run the baseline again.
