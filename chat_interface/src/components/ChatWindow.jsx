import {useState, useEffect} from "react";

const API_URL = "http://127.0.0.1:8000"

function ChatWindow(){
    const [messages, setMessages] = useState([])
    const [loading, setLoading] = useState(false)
    const [input, setInput] = useState("")

    const [thread_id] = useState(()=>{
        let id = localStorage.getItem("thread_id")
        if(!id){
            id = crypto.randomUUID()
            localStorage.setItem("thread_id", id)
        }
        
        return id;
    })
    
    useEffect(()=>{
        async function load_messages(){
            try{

            
                const response = await fetch(`${API_URL}/threads/${thread_id}/messages`)

                if(!response.ok){
                    throw new Error("Failed to fetch response")
                }

                const data = await response.json()

                setMessages(data.messages.map((msg)=>({
                    role: msg.role === "assistant" ? "AI" : msg.role,
                    content: msg.content,
                    toolEvents: msg.toolEvents || []
                })));
            }catch (error){
                console.error(error)
            }
        }

        load_messages()
    }, [thread_id])


    //update the most recent assistent message
    function updateLastAssistent(updater){
        setMessages((prev)=>{
            let updated = [...prev]
            let index = updated.length - 1
            
            if(index < 0 || updated[index].role !== "AI"){
                return prev
            }
            updated[index] = updater(updated[index])
            
            return updated
        })
    }

    //Process application level events from backend
    function handleEvent(data){
        if(data.type === 'token'){
            updateLastAssistent((msg)=>({
                ...msg,
                content: msg.content + data.content
            }))
        }else if(data.type === 'tool_start'){
            updateLastAssistent((msg)=>({
                ...msg,
                toolEvents:[
                    ...msg.toolEvents,
                    {
                        ...data,
                        status: "running"
                    }
                ]
            }));
        }else if(data.type === 'tool_end'){
            updateLastAssistent((msg)=>({
                ...msg,
                toolEvents: msg.toolEvents.map((tool)=>
                    tool.tool_call_id === data.tool_call_id
                    ? {
                        ...tool,
                        status: "completed",
                        output: data.output
                    } : tool
                )
            }))
        } else if (data.type === 'tool_error'){
            updateLastAssistent((msg)=>({
                ...msg,
                toolEvents: msg.toolEvents.map((tool)=>
                    tool.tool_call_id === data.tool_call_id
                    ? {
                        ...tool,
                        status: "error",
                        error: data.error
                    }: tool
                )
            }))
        }else if (data.type === "done"){
            updateLastAssistent((msg)=>({
                ...msg,
                status: "completed"
            }))
        }else if(data.type === "error"){
            throw new Error(data.content)
        }

    }

    function processSSEFrames(buffer){
        const events = buffer.split(/\r?\n\r?\n/);
        const remainingBuffer = events.pop() ?? "";

        
        for(const event of events){
            const dataline = event.split(/\r?\n/).find((line)=> line.startsWith("data:"));

            if(!dataline) continue;

            const data = JSON.parse(dataline.slice(5).trim())

            handleEvent(data)
        }

        return remainingBuffer
    }


    async function sendMessage(e) {
        e.preventDefault();

        const message = input.trim();

        if(!message || loading) return;

        setInput("")
        setLoading(true)

        setMessages((prev)=>[
            ...prev,
           {role: "user", content: message},
            {    role: "AI", 
                content: "",
                toolEvents: [],
                status: "streaming"
            }   
        ])     

        //console.log(messages)

        try{
            const response = await fetch(`${API_URL}/chat/`, {
                method: "POST",
                headers: {
                    "content-type": "application/json"
                },
                body: JSON.stringify({
                    message,
                    thread_id
                })

            });

            if(!response.ok){
                throw new Error(`HTTP error: ${response.status}`)
            }
            if(!response.body){
                throw new Error("Resposne body is not Repeatable")
            }

            const reader = response.body.getReader()
            const decoder = new TextDecoder()   

            let buffer = "";

            while(true){
                const {value,done} = await reader.read()
                
                if(done) break;

                buffer += decoder.decode(value,{stream:true})
                buffer = processSSEFrames(buffer)               
                
            }

            buffer += decoder.decode()
            buffer = processSSEFrames(buffer)

        }catch(error){
            console.error("Chat error: ", error)

            updateLastAssistent((msg)=>({
                ...msg,
                status: "error",
                error: error.message
            }))
        }finally{
            setLoading(false)
        }
    }

    return (
        <div className="chat-container">
            <div className="messages">
                {messages.map((msg, index)=>{
                    return (<div key = {index} className= {`message ${msg.role}`}>
                            <strong>{msg.role === "user" ? "you" : "AI"}</strong>
                            {/*Tool execution timeline*/} 
                            {msg.toolEvents?.map((tool)=>(
                                <div key= {tool.tool_call_id} className="tool-event">
                                    <strong>{tool.tool_name}</strong>
                                    <p>Input: {JSON.stringify(tool.args)}</p>
                                    <p>Status: {tool.status}</p>
                                    {tool.status === "completed" && (
                                        <p>Output: {String(tool.output)}</p>
                                    )}

                                    {tool.status === "error" && (
                                        <p className="error">
                                            {msg.error}
                                        </p>
                                    )}
                                </div>
                            ))}

                            <p>{msg.content}</p>
                            </div>
                        )

                })}


                {loading && <p>Assistant is thinking ...</p>}
            </div>

            <form onSubmit={sendMessage}>
                <input value = {input}
                    onChange={(e)=>{setInput(e.target.value)}}
                    placeholder="Ask Something..."
                    disabled = {loading}
                />
                <button type = "submit" disabled = {loading || !input.trim()}>send</button>
            </form>
        </div>
    )

}
export default ChatWindow;